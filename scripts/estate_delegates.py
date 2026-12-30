#!/usr/bin/env -S uv run python
# /// script
# requires-python = ">=3.13"
# dependencies = ["plumbum", "cyclopts"]
# ///
"""Check direct preview delegates without executing Make or consumer code."""

import re
import sys
from collections.abc import Mapping

from cyclopts import App
from plumbum import ProcessExecutionError, local
from plumbum.commands import CommandNotFound

if __package__:
    from .estate_machinery import ScanError, committed_files
else:
    from estate_machinery import ScanError, committed_files

OPERATIONS = {
    "up": {"environment create", "environment update", "run create"},
    "down": {"environment delete"},
    "status": {"environment get"},
    "logs": {"logs get"},
}
PAIR = {"LOCAL_K8S_ENGINE": "podman", "LOCAL_K8S_PROVIDER": "kind"}


def translate(
    app: str, selectors: Mapping[str, str], *, configured: bool
) -> tuple[str, ...]:
    """Consume only Episodic's supported pair and emit no substrate arguments."""
    if app not in {"episodic", "ghillie", "wildside", "corbusier"}:
        raise ValueError("Expected a known application")
    if not selectors:
        return ()
    if configured:
        raise ValueError("Mixed legacy and replacement configuration")
    if (app, selectors) != ("episodic", PAIR):
        raise ValueError("Unsupported or mixed legacy preview selectors")
    return ()


def _recipe(text: str, target: str) -> str:
    """Require one prerequisite-free declaration and one direct recipe."""
    declarations = re.findall(rf"^local-k8s-{target}\s*:(.*)$", text, re.MULTILINE)
    if len(declarations) != 1 or declarations[0].partition("#")[0].strip():
        return ""
    match = re.search(
        rf"^local-k8s-{target}\s*:.*\n((?:\t.*(?:\n|$))+)", text, re.MULTILINE
    )
    return match[1].strip().removeprefix("@") if match else ""


def _finite_logs(args: list[str]) -> bool:
    """Reject implicit follow mode and require one positive explicit limit."""
    if args.count("--limit") != 1:
        return False
    value = args[args.index("--limit") + 1 :][:1]
    return bool(value and re.fullmatch("[1-9][0-9]*", value[0]))


def _direct(target: str, recipe: str) -> bool:
    """Recognize the literal command subset suitable for static review."""
    if not re.fullmatch(r"khufu [a-z0-9A-Z._/ =:-]+", recipe):
        return False
    tokens = recipe.split()
    if " ".join(tokens[1:3]) not in OPERATIONS[target]:
        return False
    args = tokens[3:]
    if any(
        arg.partition("=")[0] in {"--app", "--engine", "--provider", "--follow"}
        for arg in args
    ):
        return False
    return target != "logs" or _finite_logs(args)


def unfit_targets(revision: str) -> tuple[str, ...]:
    """Return preview operations requiring migration at one immutable commit."""
    git = local["git"]["--no-replace-objects"]
    for name, _, oid in committed_files(git, revision):
        if name == "Makefile":
            body = git("cat-file", "blob", oid)
            body = re.sub(r"(?m)^[ ]*(?:#.*)?\n", "", body)
            return tuple(
                key for key in OPERATIONS if not _direct(key, _recipe(body, key))
            )
    raise ScanError("Expected a committed root Makefile")


def check(revision: str) -> None:
    """Fail the CI comparison on any unsupported target or missing source."""
    try:
        problems = unfit_targets(revision)
    except (ScanError, CommandNotFound, ProcessExecutionError, ValueError, OSError):
        sys.exit("Cannot inspect the committed preview targets")
    if problems:
        sys.exit("Review local-k8s targets: " + ", ".join(problems))


if __name__ == "__main__":
    app = App()
    app.default(check)
    app(sys.argv[1:])
