import io
import json

from socks_bastion import hetzner

SERVER_TYPES = {
    "server_types": [
        {"id": 1, "name": "cax11", "deprecation": None},
        {"id": 2, "name": "cx22", "deprecation": {"announced": "2025-06-01"}},
        {"id": 3, "name": "cpx99", "deprecation": None},
        {"id": 4, "name": "cax21", "deprecation": None},
        {"id": 5, "name": "cax31", "deprecation": None},
    ]
}
DATACENTERS = {
    "datacenters": [
        {"location": {"name": "nbg1"}, "server_types": {"available": [1, 2]}},
        {"location": {"name": "ash"}, "server_types": {"available": [3]}},
        {"location": {"name": "nbg1"}, "server_types": {"available": [4]}},
    ]
}


def _fake_urlopen(seen):
    def fake(request, timeout):
        seen.append(request)
        payload = SERVER_TYPES if "server_types" in request.full_url else DATACENTERS
        return io.BytesIO(json.dumps(payload).encode())

    return fake


def test_available_server_types(monkeypatch):
    seen = []
    monkeypatch.setattr(hetzner.urllib.request, "urlopen", _fake_urlopen(seen))
    types = hetzner.available_server_types("test-token", "nbg1")
    assert types == ["cax11", "cax21"]
    assert all(r.get_header("Authorization") == "Bearer test-token" for r in seen)


def test_available_server_types_other_location(monkeypatch):
    monkeypatch.setattr(hetzner.urllib.request, "urlopen", _fake_urlopen([]))
    assert hetzner.available_server_types("test-token", "ash") == ["cpx99"]


def test_available_server_types_unknown_location(monkeypatch):
    monkeypatch.setattr(hetzner.urllib.request, "urlopen", _fake_urlopen([]))
    assert hetzner.available_server_types("test-token", "moon1") == []
