import subprocess
from types import SimpleNamespace

import pytest

from socks_bastion import cli


class FakeProc:
    def __init__(self, wait_outcome=0):
        self.wait_outcome = wait_outcome
        self.wait_timeouts = []
        self.terminate_called = False
        self.kill_called = False
        self.exited = False

    def poll(self):
        return 0 if self.exited else None

    def wait(self, timeout=None):
        self.wait_timeouts.append(timeout)
        if self.exited or self.terminate_called:
            self.exited = True
            return 0
        if isinstance(self.wait_outcome, BaseException):
            raise self.wait_outcome
        self.exited = True
        return self.wait_outcome

    def terminate(self):
        self.terminate_called = True

    def kill(self):
        self.kill_called = True
        self.exited = True


@pytest.fixture
def wired(monkeypatch):
    state = SimpleNamespace(
        chrome=FakeProc(),
        tunnel=FakeProc(),
        stack=object(),
        destroy_calls=[],
        destroy_errors=[],
        provision_error=None,
    )
    monkeypatch.setenv("HCLOUD_TOKEN", "test-token")
    monkeypatch.setattr(
        cli.hetzner, "available_server_types", lambda token, location: ["cax11", "cx23"]
    )
    monkeypatch.setattr(cli.chrome, "find_chrome", lambda: "/fake/chrome")
    monkeypatch.setattr(
        cli.chrome, "launch", lambda binary, profile_dir, port: state.chrome
    )
    monkeypatch.setattr(cli.tunnel, "find_free_port", lambda: 1080)
    monkeypatch.setattr(
        cli.tunnel, "wait_for_ssh", lambda ip, key_path, timeout=180.0: None
    )
    monkeypatch.setattr(
        cli.tunnel, "open_tunnel", lambda ip, key_path, port: state.tunnel
    )
    monkeypatch.setattr(
        cli.keys,
        "generate_keypair",
        lambda directory: (directory / "id_ed25519", "ssh-ed25519 AAAA test"),
    )
    monkeypatch.setattr(cli.stack_mod, "create_stack", lambda program: state.stack)

    def fake_provision(stack):
        if state.provision_error is not None:
            raise state.provision_error
        return "198.51.100.7"

    def fake_destroy(stack):
        state.destroy_calls.append(stack)
        if state.destroy_errors:
            raise state.destroy_errors.pop(0)

    monkeypatch.setattr(cli.stack_mod, "provision", fake_provision)
    monkeypatch.setattr(cli.stack_mod, "destroy", fake_destroy)
    return state


def run_args(extra=None):
    return cli.build_parser().parse_args(extra or [])


def test_normal_exit_destroys(wired):
    code = cli.cmd_run(run_args())
    assert code == 0
    assert wired.destroy_calls == [wired.stack]
    assert wired.tunnel.terminate_called
    assert not wired.chrome.terminate_called


def test_ttl_gate_closes_chrome_and_destroys(wired):
    wired.chrome.wait_outcome = subprocess.TimeoutExpired(cmd="chrome", timeout=1)
    code = cli.cmd_run(run_args())
    assert code == 0
    assert wired.chrome.terminate_called
    assert wired.destroy_calls == [wired.stack]


def test_ttl_deadline_passed_to_wait(wired):
    code = cli.cmd_run(run_args(["--ttl-hours", "1"]))
    assert code == 0
    ttl_wait = wired.chrome.wait_timeouts[0]
    assert 3590 <= ttl_wait <= 3600


def test_provision_failure_still_destroys(wired):
    wired.provision_error = RuntimeError("quota exceeded")
    with pytest.raises(RuntimeError):
        cli.cmd_run(run_args())
    assert wired.destroy_calls == [wired.stack]


def test_keyboard_interrupt_destroys(wired):
    wired.chrome.wait_outcome = KeyboardInterrupt()
    code = cli.cmd_run(run_args())
    assert code == 130
    assert wired.chrome.terminate_called
    assert wired.tunnel.terminate_called
    assert wired.destroy_calls == [wired.stack]


def test_sigterm_exit_destroys(wired):
    wired.chrome.wait_outcome = SystemExit(143)
    with pytest.raises(SystemExit):
        cli.cmd_run(run_args())
    assert wired.destroy_calls == [wired.stack]


def test_destroy_retries_once(wired):
    wired.destroy_errors = [RuntimeError("flaky api")]
    code = cli.cmd_run(run_args())
    assert code == 0
    assert len(wired.destroy_calls) == 2


def test_destroy_failure_reports(wired, capsys):
    wired.destroy_errors = [RuntimeError("down"), RuntimeError("down")]
    code = cli.cmd_run(run_args())
    assert code == 1
    err = capsys.readouterr().err
    assert "socks-bastion destroy" in err


def test_unknown_server_type_aborts(wired, capsys):
    code = cli.cmd_run(run_args(["--server-type", "cx22"]))
    assert code == 2
    assert wired.destroy_calls == []
    err = capsys.readouterr().err
    assert "cx22" in err
    assert "cax11, cx23" in err


def test_catalog_check_failure_does_not_block(wired, monkeypatch, capsys):
    def boom(token, location):
        raise OSError("api down")

    monkeypatch.setattr(cli.hetzner, "available_server_types", boom)
    code = cli.cmd_run(run_args())
    assert code == 0
    assert wired.destroy_calls == [wired.stack]
    assert "could not check" in capsys.readouterr().err


def test_pulumi_command_error_is_concise(wired, capsys):
    wired.provision_error = cli.CommandError(
        SimpleNamespace(code=1, stdout="boom", stderr="")
    )
    code = cli.cmd_run(run_args())
    assert code == 1
    assert wired.destroy_calls == [wired.stack]
    assert "pulumi failed" in capsys.readouterr().err


def test_missing_token(monkeypatch, capsys):
    monkeypatch.delenv("HCLOUD_TOKEN", raising=False)
    code = cli.cmd_run(run_args())
    assert code == 2
    assert "HCLOUD_TOKEN" in capsys.readouterr().err


def test_main_default_command_is_run(monkeypatch):
    seen = {}

    def fake_run(args):
        seen["args"] = args
        return 0

    monkeypatch.setattr(cli, "cmd_run", fake_run)
    assert cli.main([]) == 0
    assert seen["args"].command == "run"


def test_main_dispatches_destroy(monkeypatch):
    monkeypatch.setattr(cli, "cmd_destroy", lambda: 0)
    assert cli.main(["destroy"]) == 0


def test_cmd_destroy(wired):
    code = cli.cmd_destroy()
    assert code == 0
    assert wired.destroy_calls == [wired.stack]
