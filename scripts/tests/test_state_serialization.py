"""Keep every in-tree provisioning writer in one non-cancelling queue."""

import pytest
from workflow_loader import WORKFLOW_DIR, read_workflows


def _check_writer(job: dict) -> None:
    """Serialize callers sharing the backend, including different workflows."""
    for step in job.get("steps", []):
        action = step.get("uses", "").split("@")[0].rstrip("/")
        if action.endswith("/.github/actions/nile-valley-infra-k8s"):
            assert job.get("concurrency") == {
                "group": "nile-valley-state",
                "cancel-in-progress": False,
            }, "Provisioning jobs must serialize writes to shared state"


def test_provisioning_jobs_serialize_state_writes() -> None:
    """Check all caller jobs even when their triggers differ."""
    for workflow in read_workflows(WORKFLOW_DIR).values():
        for job in workflow["jobs"].values():
            _check_writer(job)


@pytest.mark.parametrize("cancel", [True, False, None])
def test_writer_contract(cancel: bool | None) -> None:
    """A missing guard and an interruptible writer are both unsafe."""
    job = {"steps": [{"uses": "./.github/actions/nile-valley-infra-k8s"}]}
    if cancel is not None:
        job["concurrency"] = {"group": "nile-valley-state", "cancel-in-progress": cancel}
    if cancel is False:
        _check_writer(job)
    else:
        with pytest.raises(AssertionError, match="serialize"):
            _check_writer(job)
