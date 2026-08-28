import socket
from pathlib import Path
from types import SimpleNamespace

import pytest

from socks_bastion import tunnel


def test_tunnel_command():
    cmd = tunnel.tunnel_command("198.51.100.7", Path("/keys/id_ed25519"), 1080)
    assert cmd[0] == "ssh"
    assert "-N" in cmd
    assert cmd[cmd.index("-D") + 1] == "127.0.0.1:1080"
    assert cmd[cmd.index("-i") + 1] == "/keys/id_ed25519"
    assert cmd[-1] == "root@198.51.100.7"
    assert "ExitOnForwardFailure=yes" in cmd
    assert "UserKnownHostsFile=/dev/null" in cmd


def test_ssh_check_command():
    cmd = tunnel.ssh_check_command("198.51.100.7", Path("/keys/id_ed25519"))
    assert "BatchMode=yes" in cmd
    assert cmd[-2:] == ["root@198.51.100.7", "true"]


def test_wait_for_port_success():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        tunnel.wait_for_port(port, timeout=5)


def test_wait_for_port_timeout():
    port = tunnel.find_free_port()
    with pytest.raises(TimeoutError):
        tunnel.wait_for_port(port, timeout=0.4)


def test_wait_for_port_dead_tunnel():
    port = tunnel.find_free_port()
    proc = SimpleNamespace(poll=lambda: 1, returncode=1)
    with pytest.raises(RuntimeError):
        tunnel.wait_for_port(port, proc=proc, timeout=5)


def test_wait_for_ssh_retries(monkeypatch):
    codes = iter([255, 255, 0])
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=next(codes))

    monkeypatch.setattr(tunnel.subprocess, "run", fake_run)
    monkeypatch.setattr(tunnel.time, "sleep", lambda seconds: None)
    tunnel.wait_for_ssh("198.51.100.7", Path("/keys/id_ed25519"), timeout=30)
    assert len(calls) == 3
    assert calls[0][-2:] == ["root@198.51.100.7", "true"]


def test_wait_for_ssh_timeout(monkeypatch):
    monkeypatch.setattr(
        tunnel.subprocess, "run", lambda cmd, **kwargs: SimpleNamespace(returncode=255)
    )
    monkeypatch.setattr(tunnel.time, "sleep", lambda seconds: None)
    with pytest.raises(TimeoutError):
        tunnel.wait_for_ssh("198.51.100.7", Path("/keys/id_ed25519"), timeout=0)
