import shutil
import subprocess
import sys
from pathlib import Path

DARWIN_PATHS = [
    Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
    Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
]
LINUX_BINARIES = [
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
]


def find_chrome(platform: str = sys.platform) -> str:
    if platform == "darwin":
        for path in DARWIN_PATHS:
            if path.exists():
                return str(path)
    else:
        for name in LINUX_BINARIES:
            binary = shutil.which(name)
            if binary:
                return binary
    raise FileNotFoundError("no Chrome/Chromium binary found, use --chrome-binary")


def build_args(binary: str, profile_dir: Path, socks_port: int) -> list[str]:
    return [
        binary,
        f"--user-data-dir={profile_dir}",
        f"--proxy-server=socks5://127.0.0.1:{socks_port}",
        "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1",
        "--no-first-run",
        "--no-default-browser-check",
    ]


def launch(binary: str, profile_dir: Path, socks_port: int) -> subprocess.Popen:
    return subprocess.Popen(build_args(binary, profile_dir, socks_port))
