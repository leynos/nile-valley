"""Exercise the real doctl command against a loopback Droplet list."""

from collections.abc import Callable
from pathlib import Path

import pytest
from plumbum import local

from scripts._vault_commands import collect_droplet_ips
from scripts._vault_state import VaultBootstrapError


def droplet(identifier: int, tag: str, address: str, kind: str = "public") -> dict:
    """Build a single-network Droplet for discovery."""
    return {
        "id": identifier,
        "name": f"node-{identifier}",
        "tags": [tag],
        "networks": {"v4": [{"type": kind, "ip_address": address}]},
    }


def test_discovery(scenario: Callable, tmp_path: Path) -> None:
    """Check tag filtering, deduplication and empty public address handling."""
    seed = {
        "droplets": [
            droplet(1, "other", "192.0.2.99"),
            droplet(2, "vault", "10.1.0.1", "private"),
            droplet(3, "vault", "192.0.2.1"),
            droplet(4, "vault", "192.0.2.1"),
            droplet(5, "vault", "192.0.2.2"),
            droplet(6, "internal", "10.1.0.2", "private"),
        ]
    }
    base = scenario("tagged-droplets", seed)
    wrapper = tmp_path / "doctl"
    wrapper.write_text(
        '#!/bin/sh\nexec env -i HOME="$HOME" NO_PROXY=127.0.0.1 '
        '"$SIM_ROOT/doctl" --access-token dummy --http-retry-max 0 '
        f'--api-url {base}/ --config "$HOME/config.yaml" "$@"\n'
    )
    wrapper.chmod(0o700)
    with local.env(HOME=str(tmp_path), PATH=f"{tmp_path}:/usr/bin:/bin"):
        assert collect_droplet_ips("vault") == ["192.0.2.1", "192.0.2.2"]
        for tag in ("internal", "missing"):
            with pytest.raises(VaultBootstrapError, match="No public IPv4"):
                collect_droplet_ips(tag)
