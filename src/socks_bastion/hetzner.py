import json
import urllib.request

API_BASE = "https://api.hetzner.cloud/v1"


def _get(token: str, path: str) -> dict:
    request = urllib.request.Request(
        f"{API_BASE}/{path}", headers={"Authorization": f"Bearer {token}"}
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def available_server_types(token: str, location: str) -> list[str]:
    server_types = _get(token, "server_types?per_page=50")["server_types"]
    datacenters = _get(token, "datacenters?per_page=50")["datacenters"]
    available_ids = set()
    for datacenter in datacenters:
        if datacenter["location"]["name"] == location:
            available_ids.update(datacenter["server_types"]["available"])
    return sorted(
        server_type["name"]
        for server_type in server_types
        if server_type["id"] in available_ids and not server_type.get("deprecation")
    )
