import socket
import subprocess
import time
from pathlib import Path

SSH_BASE_OPTS = [
    "-o",
    "StrictHostKeyChecking=no",
    "-o",
    "UserKnownHostsFile=/dev/null",
    "-o",
    "LogLevel=ERROR",
]


def find_free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def ssh_check_command(ip: str, key_path: Path) -> list[str]:
    return [
        "ssh",
        *SSH_BASE_OPTS,
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=5",
        "-i",
        str(key_path),
        f"root@{ip}",
        "true",
    ]


def wait_for_ssh(ip: str, key_path: Path, timeout: float = 180.0) -> None:
    cmd = ssh_check_command(ip, key_path)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if subprocess.run(cmd, capture_output=True, check=False).returncode == 0:
            return
        time.sleep(3)
    raise TimeoutError(f"ssh to {ip} not reachable within {timeout:.0f}s")


def tunnel_command(ip: str, key_path: Path, port: int) -> list[str]:
    return [
        "ssh",
        *SSH_BASE_OPTS,
        "-o",
        "ExitOnForwardFailure=yes",
        "-o",
        "ServerAliveInterval=30",
        "-o",
        "ServerAliveCountMax=3",
        "-N",
        "-D",
        f"127.0.0.1:{port}",
        "-i",
        str(key_path),
        f"root@{ip}",
    ]


def wait_for_port(
    port: int, proc: subprocess.Popen | None = None, timeout: float = 30.0
) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None:
            raise RuntimeError(f"ssh tunnel exited with code {proc.returncode}")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return
        except OSError:
            time.sleep(0.2)
    raise TimeoutError(f"local SOCKS port {port} did not open within {timeout:.0f}s")


def open_tunnel(ip: str, key_path: Path, port: int) -> subprocess.Popen:
    proc = subprocess.Popen(tunnel_command(ip, key_path, port))
    try:
        wait_for_port(port, proc)
    except Exception:
        proc.terminate()
        raise
    return proc
