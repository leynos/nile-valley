"""Exercise the gate summary with synthetic save outcomes."""

import subprocess
from pathlib import Path

from workflow_loader import WORKFLOW_DIR, load_workflow


def test_cache_summary_distinguishes_skips_from_failures(tmp_path: Path) -> None:
    """Each save has an identifier and a corresponding summary row."""
    workflow = load_workflow((WORKFLOW_DIR / "ci.yml").read_text(encoding="utf-8"))
    steps = next(iter(workflow["jobs"].values()))["steps"]
    summary = next(
        step for step in steps if step.get("name") == "Record cache observations"
    )
    saves = {
        step["id"] for step in steps if "actions/cache/save@" in step.get("uses", "")
    }
    assert saves == {"save-tooling", "save-workspace-uv", "save-tflint"}
    for key in saves:
        assert "${{ steps." + key + ".outcome }}" in summary["env"].values()
    report = tmp_path / "summary"
    env = dict.fromkeys(summary["env"], "")
    env.update(
        GITHUB_STEP_SUMMARY=str(report),
        TOOLING_SAVE="skipped",
        WORKSPACE_UV_SAVE="failure",
        TFLINT_SAVE="success",
    )
    subprocess.run(["bash", "-c", summary["run"]], env=env, check=True)
    rows = report.read_text(encoding="utf-8")
    assert "tooling save_attempted=no save_outcome=skipped" in rows
    assert "workspace-uv save_attempted=yes save_outcome=failure" in rows
    assert "tflint save_attempted=yes save_outcome=success" in rows
