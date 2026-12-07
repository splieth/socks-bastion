import pulumi
import pytest

from socks_bastion import infra

CREATED: dict[str, dict] = {}
PUBLIC_KEY = "ssh-ed25519 AAAATESTKEY socks-bastion"


class _Mocks(pulumi.runtime.Mocks):
    def __init__(self):
        self.counter = 0

    def new_resource(self, args: pulumi.runtime.MockResourceArgs):
        self.counter += 1
        resource_id = str(1000 + self.counter)
        outputs = dict(args.inputs)
        if args.typ == "hcloud:index/server:Server":
            outputs["ipv4Address"] = "203.0.113.10"
        CREATED[args.name] = {
            "typ": args.typ,
            "inputs": dict(args.inputs),
            "id": resource_id,
        }
        return [resource_id, outputs]

    def call(self, args: pulumi.runtime.MockCallArgs):
        return {}


@pytest.fixture(autouse=True)
def _mocks():
    CREATED.clear()
    pulumi.runtime.set_mocks(_Mocks(), preview=False)
    yield


@pulumi.runtime.test
def test_server_inputs():
    resources = infra.build(PUBLIC_KEY, "cx23", "debian-12", "nbg1")

    def check(_):
        server = CREATED["bastion"]["inputs"]
        assert server["serverType"] == "cx23"
        assert server["image"] == "debian-12"
        assert server["location"] == "nbg1"

    return resources.server.urn.apply(check)


@pulumi.runtime.test
def test_key_and_firewall_wiring():
    resources = infra.build(PUBLIC_KEY, "cx23", "debian-12", "nbg1")

    def check(_):
        key_id = CREATED["bastion-key"]["id"]
        firewall_id = CREATED["bastion-firewall"]["id"]
        server = CREATED["bastion"]["inputs"]
        assert server["sshKeys"] == [key_id]
        assert server["firewallIds"] == [int(firewall_id)]
        assert CREATED["bastion-key"]["inputs"]["publicKey"] == PUBLIC_KEY

    return resources.server.urn.apply(check)


@pulumi.runtime.test
def test_firewall_only_allows_ssh():
    resources = infra.build(PUBLIC_KEY, "cx23", "debian-12", "nbg1")

    def check(_):
        rules = CREATED["bastion-firewall"]["inputs"]["rules"]
        assert len(rules) == 1
        rule = rules[0]
        assert rule["direction"] == "in"
        assert rule["protocol"] == "tcp"
        assert rule["port"] == "22"
        assert set(rule["sourceIps"]) == {"0.0.0.0/0", "::/0"}

    return resources.server.urn.apply(check)
