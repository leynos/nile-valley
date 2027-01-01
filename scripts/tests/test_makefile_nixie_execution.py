"""Execution coverage for the ``nixie`` Makefile target.

Diagrams are validated through Merman only. A missing or failing Merman has to
fail the target, and the browser renderer ``mmdc`` must never run, so neither a
stale browser install nor Nixie's automatic fallback can hide the failure.
The target runs against shimmed tools, so the tests need no renderer installed.
"""

from __future__ import annotations

import os
import subprocess
import typing as typ

import pytest

from scripts.tests.gate_test_support import activate
from scripts.tests.makefile_contract_support import REPO_ROOT, gnu_make

if typ.TYPE_CHECKING:
    from cmd_mox import CmdMox

pytestmark = pytest.mark.cmd_mox(auto_lifecycle=False)

BROWSER_TOOLS = ("mmdc", "bun", "bunx", "puppeteer", "biome", "tsc")


def _stub_browser_tools(cmd_mox: CmdMox) -> None:
    """Shim every tool the removed browser and JavaScript gates relied on."""
    for tool in BROWSER_TOOLS:
        cmd_mox.stub(tool).returns(exit_code=0)


def _browser_calls(calls: list[tuple[str, list[str]]]) -> list[str]:
    """Return the browser or JavaScript tools that were invoked."""
    return [command for command, _args in calls if command in BROWSER_TOOLS]


def _make(
    cmd_mox: CmdMox, target: str
) -> tuple[int, list[tuple[str, list[str]]]]:
    """Run ``make <target>`` with the shims on ``PATH``; return status and calls."""
    activate(cmd_mox)
    completed = subprocess.run(  # noqa: S603  # fixed argument list, no shell
        [gnu_make(), "--directory", str(REPO_ROOT), target],
        # An inherited UV (`uv run` sets it, and MAKEFLAGS can carry it) puts
        # uv's directory ahead of the shims on the recipe's PATH.
        env={key: value for key, value in os.environ.items() if key not in {"UV", "MAKEFLAGS", "MFLAGS"}},
        capture_output=True,
        text=True,
        check=False,
    )
    calls = [(call.command, list(call.args)) for call in cmd_mox.journal]
    return completed.returncode, calls


def test_nixie_target_selects_merman_and_never_runs_mmdc(cmd_mox: CmdMox) -> None:
    """A passing run asks Nixie for the Merman renderer and leaves mmdc alone."""
    cmd_mox.stub("nixie").returns(exit_code=0)
    _stub_browser_tools(cmd_mox)

    status, calls = _make(cmd_mox, "nixie")

    assert status == 0, f"expected make nixie to pass, got status {status}"
    nixie_calls = [args for command, args in calls if command == "nixie"]
    assert nixie_calls == [["--renderer", "merman"]], (
        f"expected one Nixie run selecting Merman, got {nixie_calls}"
    )
    assert not _browser_calls(calls), (
        "expected make nixie never to run mmdc, Bun or Puppeteer"
    )


def test_nixie_target_fails_when_nixie_fails_without_falling_back(
    cmd_mox: CmdMox,
) -> None:
    """A renderer failure fails the target and never reaches mmdc."""
    cmd_mox.stub("nixie").returns(exit_code=1)
    _stub_browser_tools(cmd_mox)

    status, calls = _make(cmd_mox, "nixie")

    assert status != 0, "expected make nixie to fail when nixie fails"
    assert not _browser_calls(calls), (
        "expected a failing nixie never to fall back to a browser renderer"
    )


def test_check_fmt_target_runs_only_mdtablefix(cmd_mox: CmdMox) -> None:
    """Formatting is checked by mdtablefix alone; no JavaScript tool runs."""
    cmd_mox.stub("mdtablefix").returns(exit_code=0)
    _stub_browser_tools(cmd_mox)

    status, calls = _make(cmd_mox, "check-fmt")

    assert status == 0, f"expected make check-fmt to pass, got status {status}"
    commands = [command for command, _args in calls]
    assert commands == ["mdtablefix"], (
        f"expected check-fmt to run mdtablefix and nothing else, got {commands}"
    )
    assert calls[0][1][0] == "--check", (
        f"expected mdtablefix to run in check mode, got {calls[0][1]}"
    )
