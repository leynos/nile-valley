#!/usr/bin/env -S uv run python
# /// script
# requires-python = ">=3.13"
# dependencies = ["plumbum", "cyclopts"]
# ///
"""Require complete static retirement checks across five local Git trees."""

import re
import sys
import tomllib
from pathlib import Path

from cyclopts import App
from plumbum import ProcessExecutionError, local
from plumbum.commands import CommandNotFound

if __package__:
    from .estate_delegates import unfit_targets
    from .estate_machinery import ScanError, committed_files, findings
else:
    from estate_delegates import unfit_targets
    from estate_machinery import ScanError, committed_files, findings

CONSUMERS = ("corbusier", "episodic", "ghillie", "wildside")
MEMBERS = (*CONSUMERS, "khufu")
LEGACY = re.compile(r"\blocal_k(?:8s|3d)\b")
PROVIDER = re.compile(r"""(?:^|[\s"'(/])(?:docker|k3d)(?=$|[\s"',)])""")


def _khufu_blocked(revision: str) -> bool:
    """Check production package sources for legacy helper references."""
    git = local["git"]["--no-replace-objects"]
    inspected = False
    for name, category, oid in committed_files(git, revision):
        if category != "module" or not name.startswith("khufu/"):
            continue
        inspected = True
        if LEGACY.search(git("cat-file", "blob", oid)):
            return True
    if not inspected:
        raise ScanError("Expected Khufu package sources")
    return False


def _legacy_preview(revision: str) -> bool:
    """Recognize standalone helpers and obsolete providers in preview scripts."""
    git = local["git"]["--no-replace-objects"]
    for name, _, oid in committed_files(git, revision):
        if name in {"scripts/local_k8s.py", "scripts/local_k3d.py"}:
            return True
        if "preview" in name.lower() and PROVIDER.search(git("cat-file", "blob", oid)):
            return True
    return False


def _blocked(name: str, revision: str) -> bool:
    """Require the ordinary drift checks and the retirement-specific checks."""
    if local["git"]("rev-parse", "--show-prefix").strip():
        raise ScanError("Expected the Git repository root")
    if name == "khufu":
        return _khufu_blocked(revision)
    copies = findings(revision)
    targets = unfit_targets(revision)
    legacy = _legacy_preview(revision)
    return bool(copies or targets or legacy)


def _roots(repositories: dict[str, Path], pins: dict[str, str]) -> dict[str, Path]:
    """A missing or shared checkout invalidates the entire inventory."""
    if set(pins) != set(MEMBERS) or set(repositories) != set(MEMBERS):
        raise ScanError("Expected four consumers and Khufu")
    roots = {name: path.resolve() for name, path in repositories.items()}
    if len(set(roots.values())) != len(MEMBERS):
        raise ScanError("Expected distinct repositories")
    return roots


def blockers(repositories: dict[str, Path], pins: dict[str, str]) -> tuple[str, ...]:
    """Inspect every exact proposal, rejecting missing or aliased members."""
    failed = []
    try:
        roots = _roots(repositories, pins)
        for name in MEMBERS:
            with local.cwd(roots[name]):
                if _blocked(name, pins[name]):
                    failed.append(name)
    except (CommandNotFound, ProcessExecutionError, OSError, TypeError, ValueError):
        raise ScanError("Cannot verify all five committed trees") from None
    return tuple(failed)


def check(root: Path, estate: Path, revision: str) -> None:
    """Check the proposed estate and the separately supplied Khufu revision."""
    try:
        pins = tomllib.loads(estate.read_text(encoding="utf-8"))["candidate"][
            "consumers"
        ]
        if set(pins) != set(CONSUMERS):
            raise ScanError("Invalid estate members")
        result = blockers(
            {name: root / name for name in MEMBERS}, pins | {"khufu": revision}
        )
    except (ScanError, OSError, KeyError, TypeError, ValueError):
        sys.exit("Incomplete estate inspection")
    if result:
        sys.exit("Retirement blocked in " + ", ".join(result))


if __name__ == "__main__":
    app = App()
    app.default(check)
    app(sys.argv[1:])
