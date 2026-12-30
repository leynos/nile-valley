#!/usr/bin/env -S uv run python
# /// script
# requires-python = ">=3.13"
# dependencies = ["plumbum", "cyclopts"]
# ///
"""Compare committed consumer inputs with a trusted, approved estate."""

import json
import re
import sys
import tomllib
from pathlib import Path

from cyclopts import App
from plumbum import ProcessExecutionError, local
from plumbum.commands import CommandNotFound

if __package__:
    from .approved_estate import PIN_FIELDS, DriftError, read_approval
else:
    from approved_estate import PIN_FIELDS, DriftError, read_approval


def _compare(field: str, expected: object, observed: object) -> None:
    """Refuse differences, including a Boolean in place of schema version 1."""
    if type(expected) is not type(observed) or expected != observed:
        raise DriftError(f"{field} drift, expected {expected}")


def _observe(configuration: Path) -> tuple[str, str]:
    """Derive both observations from the installed qualified Khufu release."""
    from khufu.platform.resources import load_lock

    settings = json.loads(configuration.read_bytes())
    if not isinstance(settings, dict):
        raise DriftError("Expected effective platform settings")
    lock = load_lock()
    return lock.digest, lock.fingerprint(settings)


def _committed(checkout: Path, revision: str, bootstrap: str) -> tuple[dict, dict]:
    """Read both declarations at one verified commit, excluding later edits."""
    if not re.fullmatch(r"[A-Za-z0-9_./-]+", bootstrap) or any(
        part in {"", ".", ".."} for part in bootstrap.split("/")
    ):
        raise DriftError("Expected a relative bootstrap path")
    git = local["git"]["--no-replace-objects", "-C", str(checkout)]
    _compare("revision", revision, git("rev-parse", "--verify", "HEAD").strip())
    contract = tomllib.loads(git("cat-file", "blob", f"{revision}:.khufu.toml"))
    try:
        workspace = tomllib.loads(git("cat-file", "blob", f"{revision}:{bootstrap}"))
    except ProcessExecutionError:
        raise DriftError("Missing committed bootstrap") from None
    return contract, workspace["toolchain"]


def check(estate: Path, consumer: str, bootstrap: str, configuration: Path) -> None:
    """Check one consumer, for example Ghillie, against the offline baseline."""
    try:
        approved = read_approval(estate)
        revision = approved["consumers"][consumer]
        contract, pins = _committed(Path.cwd(), revision, bootstrap)
        _compare("application", consumer, contract.get("application"))
        _compare(
            "contract schema",
            approved["contract_schema"],
            contract.get("schema_version"),
        )
        for field in sorted(PIN_FIELDS):
            _compare(field, approved["toolchain"][field], pins.get(field))
        if set(pins) != PIN_FIELDS:
            raise DriftError("Unexpected bootstrap fields")
        digest, fingerprint = _observe(configuration)
        _compare("platform lock", approved["platform_lock_sha256"], digest)
        _compare("platform fingerprint", approved["platform_fingerprint"], fingerprint)
    except (
        OSError,
        ValueError,
        ImportError,
        KeyError,
        TypeError,
        AttributeError,
        CommandNotFound,
        ProcessExecutionError,
    ):
        raise DriftError(
            "Check estate inputs, Git and qualified Khufu installation"
        ) from None


def main() -> None:
    """Exit nonzero on any divergence without relaying underlying diagnostics."""
    app = App()
    app.default(check)
    try:
        app(sys.argv[1:])
    except DriftError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
