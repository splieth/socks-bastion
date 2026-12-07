import pytest

from socks_bastion import chrome


def test_find_chrome_darwin(tmp_path, monkeypatch):
    binary = tmp_path / "Google Chrome"
    binary.touch()
    monkeypatch.setattr(chrome, "DARWIN_PATHS", [tmp_path / "missing", binary])
    assert chrome.find_chrome(platform="darwin") == str(binary)


def test_find_chrome_linux(monkeypatch):
    monkeypatch.setattr(
        chrome.shutil,
        "which",
        lambda name: "/usr/bin/chromium" if name == "chromium" else None,
    )
    assert chrome.find_chrome(platform="linux") == "/usr/bin/chromium"


def test_find_chrome_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(chrome, "DARWIN_PATHS", [tmp_path / "missing"])
    with pytest.raises(FileNotFoundError):
        chrome.find_chrome(platform="darwin")


def test_build_args(tmp_path):
    args = chrome.build_args("/opt/chrome", tmp_path, 1080)
    assert args[0] == "/opt/chrome"
    assert f"--user-data-dir={tmp_path}" in args
    assert "--proxy-server=socks5://127.0.0.1:1080" in args
    assert "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1" in args
    assert "--no-first-run" in args
    assert "--no-default-browser-check" in args
