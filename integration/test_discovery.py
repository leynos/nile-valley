"""Exercise the real doctl command against a loopback Droplet list."""

from collections.abc import Callable, Iterator
from pathlib import Path
from unittest.mock import patch

import pytest
from plumbum import local

from scripts._vault_bootstrap import VaultBootstrapConfig, bootstrap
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


@pytest.fixture(autouse=True)
def local_discovery(scenario: Callable, tmp_path: Path) -> Iterator[None]:
    """Expose only a loopback doctl wrapper, keeping SSH and Vault off PATH."""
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
        '#!/bin/sh\nexec /usr/bin/env -i HOME="$HOME" NO_PROXY=127.0.0.1 '
        '"$SIM_ROOT/doctl" --access-token dummy --http-retry-max 0 '
        f'--api-url {base}/ --config "$HOME/config.yaml" "$@"\n'
    )
    wrapper.chmod(0o700)
    with local.env(HOME=str(tmp_path), PATH=str(tmp_path)):
        yield


def test_discovery() -> None:
    """Return only distinct public addresses matching the requested tag."""
    assert collect_droplet_ips("vault") == ["192.0.2.1", "192.0.2.2"]


@pytest.mark.parametrize("tag", ["internal", "missing"])
def test_bootstrap_stops_before_state_access(tmp_path: Path, tag: str) -> None:
    """Failed discovery must leave bootstrap recovery material untouched."""
    state = tmp_path / "state.json"
    config = VaultBootstrapConfig("https://vault.invalid", tag, state)
    with patch("scripts._vault_bootstrap.load_state") as load:
        with pytest.raises(VaultBootstrapError, match="No public IPv4"):
            bootstrap(config)
        load.assert_not_called()
    assert not state.exists()
