import argparse
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("GRPC_VERBOSITY", "ERROR")

from pulumi.automation import CommandError

from . import chrome, hetzner, keys, tunnel
from . import stack as stack_mod
from .infra import make_program


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="socks-bastion",
        description="Disposable Hetzner bastion host as SOCKS proxy for a Chrome session",
    )
    parser.add_argument("command", nargs="?", choices=["run", "destroy"], default="run")
    parser.add_argument("--server-type", default="cx23")
    parser.add_argument("--location", default="nbg1")
    parser.add_argument("--image", default="debian-12")
    parser.add_argument("--ttl-hours", type=float, default=24.0)
    parser.add_argument("--socks-port", type=int, default=None)
    parser.add_argument("--chrome-binary", default=None)
    return parser


def _install_sigterm_handler() -> None:
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))


def _terminate(proc, timeout: float = 15.0) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def _destroy_with_retry(stack) -> int:
    for attempt in (1, 2):
        try:
            print("destroying bastion ...")
            stack_mod.destroy(stack)
            print("bastion destroyed")
            return 0
        except Exception as exc:  # noqa: BLE001 - retry whatever went wrong
            print(f"destroy attempt {attempt} failed: {exc}", file=sys.stderr)
    print(
        "DESTROY FAILED - the server may still be running and billing.", file=sys.stderr
    )
    print(
        "Run 'socks-bastion destroy' or delete it in the Hetzner console.",
        file=sys.stderr,
    )
    return 1


def _check_server_type(token: str, args: argparse.Namespace) -> bool:
    try:
        available = hetzner.available_server_types(token, args.location)
    except (OSError, ValueError, KeyError) as exc:
        print(
            f"warning: could not check available server types: {exc}", file=sys.stderr
        )
        return True
    if args.server_type in available:
        return True
    print(
        f"server type '{args.server_type}' is not available in {args.location} right now",
        file=sys.stderr,
    )
    print(f"available: {', '.join(available)}", file=sys.stderr)
    return False


def cmd_run(args: argparse.Namespace) -> int:
    token = os.environ.get("HCLOUD_TOKEN")
    if not token:
        print("HCLOUD_TOKEN is not set", file=sys.stderr)
        return 2

    binary = args.chrome_binary or chrome.find_chrome()
    port = args.socks_port or tunnel.find_free_port()
    if not _check_server_type(token, args):
        return 2

    deadline = time.monotonic() + args.ttl_hours * 3600
    _install_sigterm_handler()

    chrome_proc = None
    tunnel_proc = None
    stack = None
    exit_code = 0
    with tempfile.TemporaryDirectory(
        prefix="socks-bastion-", ignore_cleanup_errors=True
    ) as tmp:
        tmp_path = Path(tmp)
        try:
            key_path, public_key = keys.generate_keypair(tmp_path)
            program = make_program(
                public_key, args.server_type, args.image, args.location
            )
            stack = stack_mod.create_stack(program)
            print("provisioning bastion ...")
            ip = stack_mod.provision(stack)
            print(f"bastion running at {ip}")

            tunnel.wait_for_ssh(ip, key_path)
            tunnel_proc = tunnel.open_tunnel(ip, key_path, port)
            print(f"socks5 proxy on 127.0.0.1:{port}")

            profile_dir = tmp_path / "chrome-profile"
            profile_dir.mkdir()
            chrome_proc = chrome.launch(binary, profile_dir, port)
            print(f"chrome started, quit it (or wait {args.ttl_hours:g}h) to tear down")

            try:
                chrome_proc.wait(timeout=max(0.0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                print("ttl reached, closing chrome")
        except CommandError:
            print("pulumi failed, see output above", file=sys.stderr)
            exit_code = 1
        except KeyboardInterrupt:
            print("\ninterrupted, tearing down")
            exit_code = 130
        finally:
            _terminate(chrome_proc)
            _terminate(tunnel_proc)
            if stack is not None:
                exit_code = max(exit_code, _destroy_with_retry(stack))
    return exit_code


def cmd_destroy() -> int:
    if not os.environ.get("HCLOUD_TOKEN"):
        print("HCLOUD_TOKEN is not set", file=sys.stderr)
        return 2
    stack = stack_mod.create_stack(lambda: None)
    return _destroy_with_retry(stack)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "destroy":
        return cmd_destroy()
    return cmd_run(args)
