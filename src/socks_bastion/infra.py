from collections.abc import Callable
from dataclasses import dataclass

import pulumi
import pulumi_hcloud as hcloud


@dataclass
class BastionResources:
    ssh_key: hcloud.SshKey
    firewall: hcloud.Firewall
    server: hcloud.Server


def build(
    public_key: str, server_type: str, image: str, location: str
) -> BastionResources:
    ssh_key = hcloud.SshKey("bastion-key", public_key=public_key)
    firewall = hcloud.Firewall(
        "bastion-firewall",
        rules=[
            hcloud.FirewallRuleArgs(
                direction="in",
                protocol="tcp",
                port="22",
                source_ips=["0.0.0.0/0", "::/0"],
            )
        ],
    )
    server = hcloud.Server(
        "bastion",
        server_type=server_type,
        image=image,
        location=location,
        ssh_keys=[ssh_key.id],
        firewall_ids=[firewall.id.apply(int)],
    )
    return BastionResources(ssh_key=ssh_key, firewall=firewall, server=server)


def make_program(
    public_key: str, server_type: str, image: str, location: str
) -> Callable[[], None]:
    def program() -> None:
        resources = build(public_key, server_type, image, location)
        pulumi.export("ipv4", resources.server.ipv4_address)

    return program
