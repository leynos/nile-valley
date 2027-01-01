"""Where the workflows run, and which events can reach them.

Split from :mod:`scripts.tests.test_workflow_contracts`, which asks what
the jobs install and cache. These ask two questions about reachability:
which events start a run, and which runner a job lands on once one does.
No code file in this repository may exceed 400 lines, and the two sets
together did.

The rules themselves are driven twice. Each is asserted against this
repository's own workflows, which is what makes it a contract, and the
readers underneath are driven separately with declarations written to
break them, which is what makes the rule provable: a rule exercised only
against correct sources passes whether or not it works.
"""

from __future__ import annotations

import typing as typ

import pytest
from workflow_contract_support import (
    Workflow,
    iter_jobs,
    iter_steps,
    load_workflows,
    runner_labels,
)
from workflow_placement_support import (
    GATE_WORKFLOW,
    GITHUB_HOSTED_LABELS,
    TRUNK_BRANCH,
    TRUNK_REFERENCE,
    UNREADABLE_RUNNER,
    labels_in_expression,
    workflow_named,
)

#: A declaration whose condition carries a quoted literal of its own.
#: This is the event-keyed placement form the estate uses where a lane
#: serves both a pull request and a schedule, and the reader must not
#: mistake `pull_request` for a runner label.
EVENT_KEYED_DECLARATION: typ.Final = (
    "${{ github.event_name == 'pull_request'"
    " && 'ubuntu-latest' || 'ubicloud-standard-8' }}"
)


@pytest.fixture(name="workflows", scope="module")
def workflows_fixture() -> tuple[Workflow, ...]:
    """Parse every workflow document once for the whole module."""
    return load_workflows()


def test_the_gate_runs_on_trunk_as_well_as_on_a_pull_request(
    workflows: tuple[Workflow, ...],
) -> None:
    """The gate fires on a push to trunk, not only before one.

    Without it a merge that breaks the gate is invisible until somebody
    opens the next pull request, and the trunk-guarded cache saves below
    have no event that can reach them.

    Mutation: deleting the `push` trigger from `ci.yml` failed this.
    """
    gate = workflow_named(workflows, GATE_WORKFLOW)
    push = gate.triggers.get("push")

    assert "push" in gate.triggers, f"{GATE_WORKFLOW} declares no push trigger"
    assert isinstance(push, dict) and TRUNK_BRANCH in push.get("branches", []), (
        f"{GATE_WORKFLOW}'s push trigger must name {TRUNK_BRANCH}: {push!r}"
    )


def test_every_trunk_guarded_step_has_an_event_that_reaches_it(
    workflows: tuple[Workflow, ...],
) -> None:
    """A step guarded on trunk must have an automatic trigger that produces it.

    This is the contract the other two could not supply.
    `test_cache_writes_are_restricted_to_trunk` asserts each save carries
    the guard and `test_every_restored_cache_has_a_matching_save` asserts
    the keys pair, and both passed for months while `ci.yml` had no push
    trigger at all: every save was skipped on every run, the repository
    held zero cache entries, and each restore found nothing. A guard
    asserted on a step that nothing can reach is worse than no guard,
    because it reads as a mechanism.

    A `workflow_dispatch` is deliberately not counted. It can be aimed at
    trunk, so it satisfies the guard in principle, and a cache written
    only when somebody presses a button is written never.

    Mutation: deleting the `push` trigger failed this as well as the test
    above, which is the point; restoring only `workflow_dispatch`, the
    state before this branch, also failed it.
    """
    for workflow in workflows:
        guarded = [
            (job, step)
            for job, step in iter_steps((workflow,))
            if TRUNK_REFERENCE in step.condition
        ]
        if not guarded:
            continue
        assert workflow.writes_trunk_automatically(TRUNK_BRANCH), (
            f"{workflow.name} guards "
            f"{[f'{job.qualified_name}/{step.name}' for job, step in guarded]} "
            f"on {TRUNK_REFERENCE}, but declares no trigger that produces it "
            f"without a person: {sorted(workflow.triggers)}"
        )


def test_no_runner_selection_hides_a_line_break(
    workflows: tuple[Workflow, ...],
) -> None:
    """A `runs-on` expression must parse to a single line.

    A folded scalar keeps the break of a more-indented continuation, so
    the parsed value carries a newline inside the expression. GitHub
    evaluates it regardless and the job lands on the right runner, which
    is exactly why a green run proves nothing and this is read from the
    parsed document instead.

    Mutation: indenting the continuation of `build`'s `runs-on` one level
    deeper failed this.
    """
    for job in iter_jobs(workflows):
        assert "\n" not in job.raw_runs_on, (
            f"{job.qualified_name}'s runs-on carries a line break, so the "
            f"expression is split across lines: {job.raw_runs_on!r}"
        )


def test_a_quoted_condition_value_is_not_read_as_a_runner() -> None:
    """A literal in the condition is not a label the job can land on.

    `runs-on: ${{ github.event_name == 'pull_request' && ... }}` is a
    valid declaration: GitHub Actions requires single quotes for string
    literals, so an event-keyed placement has no other spelling. A
    reader that gathered every quoted literal returned `pull_request`
    among the runners, and `test_non_build_jobs_stay_github_hosted`
    then rejected the declaration for naming a runner that does not
    exist.

    Driven with a declaration written here rather than with the
    repository's own, which carries no quoted condition today: a rule
    proved only by the sources it guards is proved by nothing.
    """
    labels = labels_in_expression(EVENT_KEYED_DECLARATION)

    assert labels == ("ubuntu-latest", "ubicloud-standard-8"), labels
    assert "pull_request" not in labels, (
        "a quoted value in the condition was read as a runner label"
    )


@pytest.mark.parametrize(
    "declaration",
    [
        pytest.param("${{ matrix.runner }}", id="matrix"),
        pytest.param("${{ needs.pick.outputs.runner }}", id="job-output"),
        pytest.param("${{ vars.RUNNER }}", id="variable"),
    ],
)
def test_an_unreadable_expression_is_not_read_as_no_runner(declaration: str) -> None:
    """A `runs-on` this reader cannot follow must fail the contracts, not skip them.

    `test_non_build_jobs_stay_github_hosted` and the registry contract
    both skip a job that declares no runner, which is right for a job
    that calls a reusable workflow. An expression naming its runner
    somewhere this reader does not follow returned nothing at all and
    took the same path, so the job passed every placement contract by
    being unreadable. The reader returns a sentinel instead, which is in
    no hosted set and in no registry, so those contracts refuse it.

    Mutation: returning an empty tuple for these declarations failed
    this test.
    """
    labels = runner_labels(declaration)

    assert labels == (UNREADABLE_RUNNER,), labels
    assert UNREADABLE_RUNNER not in GITHUB_HOSTED_LABELS, (
        "the sentinel must not be admitted as a GitHub-hosted runner"
    )
