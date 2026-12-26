"""Bootstrap orchestration for the Vault appliance."""

from __future__ import annotations

from typing import Any

from ._vault_commands import (
    build_vault_env,
    collect_droplet_ips,
    ensure_approle,
    ensure_kv_engine,
    fetch_vault_status,
    initialise_vault,
    run_command,  # re-exported for tests
    unseal_vault,
    verify_vault_service,
)
from ._vault_state import (
    VaultBootstrapConfig,
    VaultBootstrapError,
    VaultBootstrapState,
    load_state,
    save_state,
)

__all__ = [
    "VaultBootstrapConfig",
    "VaultBootstrapError",
    "VaultBootstrapState",
    "bootstrap",
    "build_vault_env",
    "collect_droplet_ips",
    "ensure_approle",
    "ensure_kv_engine",
    "fetch_vault_status",
    "initialise_vault",
    "run_command",
    "unseal_vault",
    "verify_vault_service",
]


def _discover_and_verify(config: VaultBootstrapConfig) -> None:
    """Collect droplet addresses and confirm the Vault service is reachable.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> replies = [
    ...     '[{"networks":{"v4":[{"type":"public","ip_address":"203.0.113.10"}]}}]',
    ...     'active',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _discover_and_verify(cfg)
    >>> command.called
    True
    """

    addresses = collect_droplet_ips(config.droplet_tag)
    verify_vault_service(addresses, config)


def _ensure_initialized(
    config: VaultBootstrapConfig,
    state: VaultBootstrapState,
    env: dict[str, str],
) -> tuple[VaultBootstrapState, dict[str, Any]]:
    """Ensure Vault is initialised and persist the resulting state.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> replies = [
    ...     '{"initialized": false}',
    ...     '{"unseal_keys_b64": ["key"], "root_token": "root"}',
    ...     '{"initialized": true, "sealed": false}',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _ensure_initialized(cfg, VaultBootstrapState(), {})[1]['initialized']
    True
    """

    status = fetch_vault_status(env)
    if status.get("initialized", False):
        return state, status

    state = initialise_vault(config, env)
    save_state(config.state_file, state)
    refreshed = fetch_vault_status(env)
    return state, refreshed


def _ensure_unsealed(
    state: VaultBootstrapState,
    env: dict[str, str],
    status: dict[str, Any],
) -> None:
    """Unseal Vault when necessary, validating success along the way.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> state = VaultBootstrapState(unseal_keys=['key'], root_token='root')
    >>> replies = [
    ...     '{"initialized": true, "sealed": false}',
    ...     '{"initialized": true, "sealed": false}',
    ...     '{"initialized": true, "sealed": false}',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     health = {'sealed': True}
    ...     _ensure_unsealed(state, {}, health)
    ...     health['sealed']
    False
    """

    if not status.get("sealed", False):
        return
    if not state.unseal_keys:
        raise VaultBootstrapError(
            "Vault is sealed but no unseal keys are recorded in the state file"
        )

    unseal_vault(env, state)
    refreshed = fetch_vault_status(env)
    status.clear()
    status.update(refreshed)
    if status.get("sealed", False):
        msg = "Vault remains sealed after unseal attempts"
        raise VaultBootstrapError(msg)


def _configure_vault(
    config: VaultBootstrapConfig,
    state: VaultBootstrapState,
    env: dict[str, str],
) -> None:
    """Enable the KV engine and ensure the AppRole is provisioned.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> state = VaultBootstrapState(unseal_keys=['key'], root_token='root')
    >>> replies = [
    ...     '{}',
    ...     '',
    ...     '{}',
    ...     '',
    ...     '',
    ...     '',
    ...     'role',
    ...     '{"data":{"secret_id":"example"}}',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _configure_vault(cfg, state, {})
    ...     state.approle_role_id
    'role'
    """

    ensure_kv_engine(config, env)
    ensure_approle(config, env, state)


def bootstrap(config: VaultBootstrapConfig) -> VaultBootstrapState:
    """Execute the bootstrap workflow and return the resulting state.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> replies = [
    ...     '[{"networks":{"v4":[{"type":"public","ip_address":"203.0.113.10"}]}}]',
    ...     'active',
    ...     '{"initialized": false}',
    ...     '{"unseal_keys_b64": ["key"], "root_token": "root"}',
    ...     '{"initialized": true, "sealed": false}',
    ...     '{}',
    ...     '',
    ...     '{}',
    ...     '',
    ...     '',
    ...     '',
    ...     'role',
    ...     '{"data":{"secret_id":"example"}}',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     bootstrap(cfg).root_token
    'root'
    """

    _discover_and_verify(config)

    state = load_state(config.state_file)
    env_without_token = build_vault_env(config, token=None)
    state, status = _ensure_initialized(config, state, env_without_token)
    _ensure_unsealed(state, env_without_token, status)

    if state.root_token is None:
        msg = "Missing root token in state; cannot continue"
        raise VaultBootstrapError(msg)

    env_with_token = build_vault_env(config, token=state.root_token)
    _configure_vault(config, state, env_with_token)
    save_state(config.state_file, state)
    return state
