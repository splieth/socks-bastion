# socks-bastion

Spins up a disposable Hetzner Cloud server with Pulumi, opens an SSH SOCKS tunnel to it and starts Chrome preconfigured to use that tunnel as its proxy.  When you quit Chrome, the server is destroyed. A 24 hour limit acts as an  upper bound: after that, Chrome is closed and the server is destroyed as well.

## Requirements

- uv
- Pulumi CLI (`brew install pulumi`), no Pulumi account needed (state is kept locally)
- OpenSSH client
- Google Chrome or Chromium
- Hetzner Cloud API token in `HCLOUD_TOKEN`

## Usage
```bash
    export HCLOUD_TOKEN=...
    uv run socks-bastion
```

Quit Chrome completely (Cmd+Q on macOS) to trigger the teardown.

Clean up leftovers after a crash:

    uv run socks-bastion destroy

## Options

```
    --server-type    Hetzner server type (default: cx23)
    --location       Hetzner location (default: nbg1)
    --image          OS image (default: debian-12)
    --ttl-hours      Hard lifetime limit (default: 24)
    --socks-port     Local SOCKS port (default: random free port)
    --chrome-binary  Path to the Chrome binary (default: auto-detected)
```

## Notes

- The 24h limit is enforced by the local process. If that process is killed hard, run `socks-bastion destroy` to remove the server.
- Chrome runs with a throwaway profile so the proxy settings apply to a dedicated instance; the profile is deleted after the session.
- The default cx23 costs about 0.006 EUR per hour. Before provisioning, the requested server type is checked against live availability in the chosen location; on mismatch the currently available types are listed.
- Pulumi state is kept in `~/.socks-bastion` (override with `SOCKS_BASTION_HOME`).

## Development

```
    uv sync
    uv run pytest
```