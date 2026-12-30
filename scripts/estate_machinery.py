#!/usr/bin/env -S uv run python
# /// script
# requires-python = ">=3.13"
# dependencies = ["plumbum", "cyclopts"]
# ///
"""Check one immutable consumer commit without executing its files."""

import json
import re
import sys
from pathlib import PurePosixPath

from cyclopts import App
from plumbum import ProcessExecutionError, local
from plumbum.commands import CommandNotFound

if __package__:
    from .machinery_policy import classify, scope
else:
    from machinery_policy import classify, scope

MAX_BYTES = 2 * 1024 * 1024


class ScanError(Exception):
    """The selected commit could not be inspected completely."""


def _require_commit(git, revision: str) -> None:
    """Only immutable commit objects identify candidate trees."""
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ScanError("Expected a full Git commit identifier")
    if git("cat-file", "-t", revision).strip() != "commit":
        raise ScanError("Expected a Git commit")


def committed_files(git, revision: str):
    """Yield only bounded, regular files from the exact selected commit."""
    _require_commit(git, revision)
    for record in git("ls-tree", "-rlz", revision).split("\0"):
        if not record:
            continue
        metadata, name = record.split("\t", 1)
        category = scope(PurePosixPath(name))
        if category is None:
            continue
        mode, _, oid, size = metadata.split()
        if mode not in {"100644", "100755"} or int(size) > MAX_BYTES:
            raise ScanError("Expected a regular policy input up to 2 MiB")
        yield name, category, oid


def findings(revision: str) -> tuple[tuple[str, str], ...]:
    """Collect all violations or refuse an incomplete scan."""
    try:
        git = local["git"]["--no-replace-objects"]
        results = []
        for name, category, oid in committed_files(git, revision):
            reason = classify(category, git("cat-file", "blob", oid))
            if reason:
                results.append((name, reason))
        return tuple(results)
    except (
        CommandNotFound,
        ProcessExecutionError,
        OSError,
        SyntaxError,
        ValueError,
        RecursionError,
    ):
        raise ScanError("Cannot inspect the entire candidate commit") from None


def check(revision: str) -> None:
    """Exit nonzero on any finding or unreadable candidate."""
    try:
        violations = findings(revision)
    except ScanError as error:
        sys.exit(str(error))
    if violations:
        for name, reason in violations[:20]:
            print(reason, json.dumps(name[:240]), file=sys.stderr)
        sys.exit(f"{len(violations)} files contain shared infrastructure")


if __name__ == "__main__":
    app = App()
    app.default(check)
    app(sys.argv[1:])
