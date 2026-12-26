"""Command helpers for interacting with the Vault appliance."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Any

from plumbum import local
from plumbum.commands.processes import ProcessExecutionError

from ._vault_state import (
    VaultBootstrapConfig,
    VaultBootstrapError,
    VaultBootstrapState,
)


@dataclass(slots=True)
class CommandContext:
    """Execution options for :func:`run_command`."""

    env: dict[str, str] | None = None
    stdin: str | None = None
    timeout: int | None = None


def run_command(
    command: str,
    *args: str,
    context: CommandContext | None = None,
) -> str:
    """Execute an external command and return its standard output.

    Examples
    --------
    >>> from pathlib import Path; cfg = VaultBootstrapConfig("https://vault", "tag", Path("state.json")); run_command('printf', 'hello')
    'hello'
    """

    ctx = context or CommandContext()
    bound = local[command][list(args)]
    try:
        if ctx.stdin is None:
            _, stdout, _ = bound.run(env=ctx.env, timeout=ctx.timeout)
        else:
            _, stdout, _ = (bound << ctx.stdin).run(env=ctx.env, timeout=ctx.timeout)
    except ProcessExecutionError as exc:  # pragma: no cover - surface error
        msg = f"Command {command!r} failed: {exc.stderr.strip()}"
        raise VaultBootstrapError(msg) from exc
    return stdout


def build_vault_env(config: VaultBootstrapConfig, token: str | None) -> dict[str, str]:
    """Construct the environment for Vault CLI invocations.

    Examples
    --------
    >>> from pathlib import Path; cfg = VaultBootstrapConfig("https://vault", "tag", Path("state.json")); build_vault_env(cfg, token="root")["VAULT_TOKEN"]
    'root'
    """

    env = os.environ.copy()
    env["VAULT_ADDR"] = config.vault_addr
    if config.ca_certificate is not None:
        env["VAULT_CACERT"] = str(config.ca_certificate)
    if token is not None:
        env["VAULT_TOKEN"] = token
    return env


def _load_droplets(tag: str) -> list[Any]:
    """Return the JSON payload describing Droplets for *tag*.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> replies = [
    ...     '[{"networks":{"v4":[{"type":"public","ip_address":"203.0.113.10"}]}}]',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _load_droplets('vault')[0]['networks']['v4'][0]['type']
    'public'
    """

    stdout = run_command(
        "doctl",
        "compute",
        "droplet",
        "list",
        "--tag-name",
        tag,
        "--output",
        "json",
    )
    try:
        droplets = json.loads(stdout)
    except json.JSONDecodeError as exc:  # pragma: no cover - defensive guard
        msg = f"doctl returned invalid JSON for tag {tag!r}: {exc}"
        raise VaultBootstrapError(msg) from exc
    if not isinstance(droplets, list):
        msg = "doctl JSON root must be a list"
        raise VaultBootstrapError(msg)
    return droplets


def _iter_public_ipv4(droplets: Iterable[dict[str, Any]]) -> Iterator[str]:
    """Yield deduplicated public IPv4 addresses from *droplets*.

    Examples
    --------
    >>> list(_iter_public_ipv4([
    ...     {"networks": {"v4": [
    ...         {"type": "public", "ip_address": "203.0.113.10"},
    ...         {"type": "private", "ip_address": "10.0.0.5"},
    ...     ]}}
    ... ]))
    ['203.0.113.10']
    """

    seen: dict[str, None] = {}
    for droplet in droplets:
        networks = droplet.get("networks", {})
        for interface in networks.get("v4", []):
            if interface.get("type") != "public":
                continue
            ip = interface.get("ip_address")
            if not ip or ip in seen:
                continue
            seen[ip] = None
            yield ip


def collect_droplet_ips(tag: str) -> list[str]:
    """Return public IPv4 addresses for Droplets tagged with *tag*.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> replies = [
    ...     '[{"networks":{"v4":[{"type":"public","ip_address":"203.0.113.10"}]}}]',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     collect_droplet_ips('vault')
    ['203.0.113.10']
    """

    droplets = _load_droplets(tag)
    addresses = list(_iter_public_ipv4(droplets))
    if not addresses:
        msg = f"No public IPv4 addresses found for Droplets tagged {tag!r}"
        raise VaultBootstrapError(msg)
    return addresses


def _attempt_service_check(ssh_args: list[str]) -> str:
    """Execute a single SSH service check and return the output.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> replies = [
    ...     'active',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _attempt_service_check(['host', 'systemctl', 'is-active', 'vault'])
    'active'
    """

    output = run_command(
        "ssh",
        *ssh_args,
        context=CommandContext(timeout=30),
    )
    return output.strip()


def _probe_vault_service(address: str, ssh_args: list[str]) -> None:
    """Assert the Vault systemd unit reports as active for *address*.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> replies = [
    ...     'active',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _probe_vault_service('host', ['host', 'systemctl', 'is-active', 'vault'])
    >>> command.called
    True
    """

    last_error: VaultBootstrapError | None = None
    for attempt in range(3):
        try:
            output = _attempt_service_check(ssh_args)
        except VaultBootstrapError as exc:
            last_error = exc
        else:
            if output == "active":
                return
            msg = (
                "Vault service on {address} is not active "
                "(reported: {output!r})"
            )
            last_error = VaultBootstrapError(msg.format(address=address, output=output))
        if attempt < 2:
            time.sleep(2)
    raise last_error or VaultBootstrapError(
        f"Vault service on {address} did not report as active"
    )


def verify_vault_service(addresses: Iterable[str], config: VaultBootstrapConfig) -> None:
    """Verify the Vault systemd unit is active on each droplet.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> replies = [
    ...     'active',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     verify_vault_service(['203.0.113.10'], cfg)
    >>> command.called
    True
    """

    ssh_args_base = [
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=accept-new",
        "-o",
        "ConnectTimeout=10",
    ]
    if config.ssh_identity is not None:
        ssh_args_base.extend(["-i", str(config.ssh_identity)])
    for address in addresses:
        target = f"{config.ssh_user}@{address}"
        ssh_args = [*ssh_args_base, target, "systemctl", "is-active", "vault"]
        _probe_vault_service(address, ssh_args)


def fetch_vault_status(env: dict[str, str]) -> dict[str, Any]:
    """Return the parsed output of ``vault status``.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> replies = [
    ...     '{"initialized": true, "sealed": false}',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     fetch_vault_status({})['sealed']
    False
    """

    stdout = run_command(
        "vault",
        "status",
        "-format=json",
        context=CommandContext(env=env),
    )
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise VaultBootstrapError(f"Invalid JSON from vault status: {exc}") from exc


def initialise_vault(config: VaultBootstrapConfig, env: dict[str, str]) -> VaultBootstrapState:
    """Initialise Vault and return the captured bootstrap material.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> replies = [
    ...     '{"unseal_keys_b64": ["key"], "root_token": "root"}',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     initialise_vault(cfg, {}).root_token
    'root'
    """

    stdout = run_command(
        "vault",
        "operator",
        "init",
        "-key-shares",
        str(config.key_shares),
        "-key-threshold",
        str(config.key_threshold),
        "-format=json",
        context=CommandContext(env=env),
    )
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise VaultBootstrapError(f"Invalid JSON from operator init: {exc}") from exc
    unseal_keys = payload.get("unseal_keys_b64")
    root_token = payload.get("root_token")
    if not isinstance(unseal_keys, list) or root_token is None:
        msg = "vault operator init did not return unseal keys and root token"
        raise VaultBootstrapError(msg)
    state = VaultBootstrapState()
    state.update_from_init(unseal_keys, root_token)
    return state


def _attempt_unseal(key: str, env: dict[str, str]) -> bool:
    """Apply an unseal key and return True if Vault is now unsealed.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> replies = [
    ...     '{"initialized": true, "sealed": false}',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _attempt_unseal('key', {})
    True
    """

    stdout = run_command(
        "vault",
        "operator",
        "unseal",
        "-format=json",
        key,
        context=CommandContext(env=env),
    )
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        msg = f"Invalid JSON from operator unseal: {exc}"
        raise VaultBootstrapError(msg) from exc
    return not payload.get("sealed", True)


def unseal_vault(env: dict[str, str], state: VaultBootstrapState) -> None:
    """Unseal Vault using the stored key shares.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> state = VaultBootstrapState(unseal_keys=['key'], root_token='root')
    >>> replies = [
    ...     '{"initialized": true, "sealed": false}',
    ...     '{"initialized": true, "sealed": false}',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     unseal_vault({}, state)
    >>> command.called
    True
    """

    if not state.unseal_keys:
        msg = "No unseal keys recorded; cannot unseal Vault"
        raise VaultBootstrapError(msg)
    for key in state.unseal_keys:
        if _attempt_unseal(key, env):
            return
    msg = "Vault remains sealed after applying all key shares"
    raise VaultBootstrapError(msg)


def _validate_kv_mount(mount_key: str, existing: dict[str, Any]) -> None:
    """Validate that an existing mount is a KV v2 engine."""

    if existing.get("type") != "kv":
        msg = f"Existing mount at {mount_key} is not a KV engine"
        raise VaultBootstrapError(msg)
    options = existing.get("options", {})
    if options.get("version") != "2":
        msg = f"Existing mount at {mount_key} is not KV v2"
        raise VaultBootstrapError(msg)


def ensure_kv_engine(config: VaultBootstrapConfig, env: dict[str, str]) -> None:
    """Enable the KV v2 secrets engine when missing.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> replies = [
    ...     '{}',
    ...     '',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     ensure_kv_engine(cfg, {})
    >>> command.called
    True
    """

    stdout = run_command(
        "vault",
        "secrets",
        "list",
        "-format=json",
        context=CommandContext(env=env),
    )
    try:
        mounts = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise VaultBootstrapError(f"Invalid JSON from secrets list: {exc}") from exc
    mount_key = f"{config.kv_mount_path.rstrip('/')}/"
    existing = mounts.get(mount_key)
    if existing is None:
        run_command(
            "vault",
            "secrets",
            "enable",
            f"-path={config.kv_mount_path}",
            "-version=2",
            "kv",
            context=CommandContext(env=env),
        )
        return
    _validate_kv_mount(mount_key, existing)


def _default_policy(config: VaultBootstrapConfig) -> str:
    """Return the default AppRole policy matching the KV mount path.

    Examples
    --------
    >>> from pathlib import Path; cfg = VaultBootstrapConfig('https://vault','tag', Path('state.json')); 'secret/data' in _default_policy(cfg)
    True
    """

    mount = config.kv_mount_path.rstrip("/")
    data_path = f"{mount}/data/*"
    metadata_path = f"{mount}/metadata/*"
    return (
        "\n".join(
            [
                f"path \"{data_path}\" {{",
                '  capabilities = ["create", "read", "update", "list"]',
                "}",
                "",
                f"path \"{metadata_path}\" {{",
                '  capabilities = ["read", "list", "delete"]',
                "}",
                "",
            ]
        )
        + "\n"
    )


def _ensure_approle_auth_enabled(env: dict[str, str]) -> None:
    """Ensure the AppRole auth method is enabled in Vault.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> replies = [
    ...     '{}',
    ...     '',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _ensure_approle_auth_enabled({})
    >>> command.called
    True
    """

    stdout = run_command(
        "vault",
        "auth",
        "list",
        "-format=json",
        context=CommandContext(env=env),
    )
    try:
        mounts = json.loads(stdout)
    except json.JSONDecodeError as exc:
        msg = f"Invalid JSON from auth list: {exc}"
        raise VaultBootstrapError(msg) from exc
    if "approle/" not in mounts:
        run_command(
            "vault",
            "auth",
            "enable",
            "approle",
            context=CommandContext(env=env),
        )


def _write_approle_policy(config: VaultBootstrapConfig, env: dict[str, str]) -> None:
    """Write the AppRole policy to Vault, loading overrides when configured.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> replies = [
    ...     '',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _write_approle_policy(cfg, {})
    >>> command.called
    True
    """

    policy_content = (
        config.approle_policy_path.read_text(encoding="utf-8")
        if config.approle_policy_path is not None
        else _default_policy(config)
    )
    run_command(
        "vault",
        "policy",
        "write",
        config.approle_policy_name,
        "-",
        context=CommandContext(env=env, stdin=policy_content),
    )


def _configure_approle_role(config: VaultBootstrapConfig, env: dict[str, str]) -> None:
    """Configure the AppRole with the desired policies and TTL values.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> replies = [
    ...     '',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _configure_approle_role(cfg, {})
    >>> command.called
    True
    """

    role_path = f"auth/approle/role/{config.approle_name}"
    run_command(
        "vault",
        "write",
        role_path,
        f"token_policies={config.approle_policy_name}",
        f"secret_id_ttl={config.secret_id_ttl}",
        f"token_ttl={config.token_ttl}",
        f"token_max_ttl={config.token_max_ttl}",
        "token_num_uses=0",
        context=CommandContext(env=env),
    )


def _fetch_role_id(config: VaultBootstrapConfig, env: dict[str, str]) -> str | None:
    """Return the AppRole role_id if Vault reports one.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> replies = [
    ...     'role',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _fetch_role_id(cfg, {})
    'role'
    """

    role_path = f"auth/approle/role/{config.approle_name}"
    stdout = run_command(
        "vault",
        "read",
        "-field=role_id",
        f"{role_path}/role-id",
        context=CommandContext(env=env),
    )
    role_id = stdout.strip()
    return role_id or None


def _generate_secret_id(config: VaultBootstrapConfig, env: dict[str, str]) -> str:
    """Generate and return a fresh AppRole secret_id.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> replies = [
    ...     '{"data":{"secret_id":"example"}}',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     _generate_secret_id(cfg, {})
    'example'
    """

    role_path = f"auth/approle/role/{config.approle_name}"
    stdout = run_command(
        "vault",
        "write",
        "-force",
        "-format=json",
        f"{role_path}/secret-id",
        context=CommandContext(env=env),
    )
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        msg = f"Invalid JSON from secret-id write: {exc}"
        raise VaultBootstrapError(msg) from exc
    secret_id = payload.get("data", {}).get("secret_id")
    if secret_id is None:
        msg = "Failed to retrieve secret_id from Vault"
        raise VaultBootstrapError(msg)
    return secret_id


def ensure_approle(config: VaultBootstrapConfig, env: dict[str, str], state: VaultBootstrapState) -> None:
    """Provision the DOKS AppRole and capture its credentials.

    Examples
    --------
    >>> from unittest.mock import patch
    >>> from pathlib import Path
    >>> cfg = VaultBootstrapConfig('https://vault', 'tag', Path('state.json'))
    >>> state = VaultBootstrapState(unseal_keys=['key'], root_token='root')
    >>> replies = [
    ...     '{}',
    ...     '',
    ...     '',
    ...     '',
    ...     'role',
    ...     '{"data":{"secret_id":"example"}}',
    ... ]
    >>> with patch("scripts._vault_commands.run_command", side_effect=replies) as command:
    ...     ensure_approle(cfg, {}, state)
    ...     state.approle_role_id
    'role'
    """

    _ensure_approle_auth_enabled(env)
    _write_approle_policy(config, env)
    _configure_approle_role(config, env)

    state.approle_role_id = _fetch_role_id(config, env)

    should_rotate = config.rotate_secret_id or not state.approle_secret_id
    if should_rotate:
        state.approle_secret_id = _generate_secret_id(config, env)


__all__ = [
    "CommandContext",
    "_attempt_service_check",
    "_attempt_unseal",
    "_configure_approle_role",
    "_default_policy",
    "_ensure_approle_auth_enabled",
    "_fetch_role_id",
    "_generate_secret_id",
    "_iter_public_ipv4",
    "_load_droplets",
    "_probe_vault_service",
    "_validate_kv_mount",
    "_write_approle_policy",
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
