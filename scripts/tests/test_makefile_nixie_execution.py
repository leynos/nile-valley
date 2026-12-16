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


def _make_nixie(cmd_mox: CmdMox) -> tuple[int, list[tuple[str, list[str]]]]:
    """Run ``make nixie`` with the shims on ``PATH``; return status and calls."""
    activate(cmd_mox)
    completed = subprocess.run(  # noqa: S603  # fixed argument list, no shell
        [gnu_make(), "--directory", str(REPO_ROOT), "nixie"],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    calls = [(call.command, list(call.args)) for call in cmd_mox.journal]
    return completed.returncode, calls


def test_nixie_target_selects_merman_and_never_runs_mmdc(cmd_mox: CmdMox) -> None:
    """A passing run asks Nixie for the Merman renderer and leaves mmdc alone."""
    cmd_mox.stub("nixie").returns(exit_code=0)
    cmd_mox.stub("mmdc").returns(exit_code=0)

    status, calls = _make_nixie(cmd_mox)

    assert status == 0, f"expected make nixie to pass, got status {status}"
    nixie_calls = [args for command, args in calls if command == "nixie"]
    assert nixie_calls == [["--renderer", "merman"]], (
        f"expected one Nixie run selecting Merman, got {nixie_calls}"
    )
    assert all(command != "mmdc" for command, _args in calls), (
        "expected make nixie never to run mmdc"
    )


def test_nixie_target_fails_when_nixie_fails_without_falling_back(
    cmd_mox: CmdMox,
) -> None:
    """A renderer failure fails the target and never reaches mmdc."""
    cmd_mox.stub("nixie").returns(exit_code=1)
    cmd_mox.stub("mmdc").returns(exit_code=0)

    status, calls = _make_nixie(cmd_mox)

    assert status != 0, "expected make nixie to fail when nixie fails"
    assert all(command != "mmdc" for command, _args in calls), (
        "expected a failing nixie never to fall back to mmdc"
    )
