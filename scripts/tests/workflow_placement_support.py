"""The repository's placement rules, and the reader that checks them.

Two things live here: the facts the placement and trigger contracts
assert about this repository, and the reader that turns a ``runs-on``
expression into the runners it can select.

Split from :mod:`scripts.tests.workflow_contract_support`, which loads the
workflow documents. The reader here takes a string rather than a document,
so a contract can drive it with a declaration written for the purpose. A
rule exercised only against the repository's own workflows can fail on a
regression and on nothing else, which means a mutation that removes it
survives.

A placement expression has one shape across the estate::

    ${{ <condition> && '<when true>' || '<when false>' }}

GitHub Actions has no ternary operator; this is the short-circuit idiom that
stands in for one. Only the two arms name runners.

Examples
--------
>>> labels_in_expression(
...     "${{ github.event_name == 'pull_request'"
...     " && 'ubuntu-latest' || 'ubicloud-standard-8' }}"
... )
('ubuntu-latest', 'ubicloud-standard-8')
"""

from __future__ import annotations

import dataclasses as dc
import re
import typing as typ

if typ.TYPE_CHECKING:
    from workflow_contract_support import Job, Workflow

#: A quoted literal that follows a result operator. A placement
#: expression names the labels it can select as the operands of `&&` and
#: `||`; a quoted literal anywhere else is part of the condition. The
#: distinction is not cosmetic: `github.event_name == 'pull_request'` is
#: a perfectly ordinary condition, and reading its operand as a label
#: reported `pull_request` as an unregistered runner and failed the
#: placement contract on a valid declaration.
_RESULT_ARM: typ.Final = re.compile(r"(?:&&|\|\|)\s*'([^']*)'")

#: Any quoted literal, used only when no result arm is found at all.
_ANY_LITERAL: typ.Final = re.compile(r"'([^']*)'")

#: `ci.yml:build` is the only repository-owned build and test job. Every
#: other job is scheduled, API-bound, or release orchestration and must
#: stay on a GitHub-hosted runner.
BUILD_JOBS: typ.Final = frozenset({"ci.yml:build"})

#: The GitHub-hosted labels this repository uses. A label outside this
#: set is a paid runner and must be registered with actionlint.
GITHUB_HOSTED_LABELS: typ.Final = frozenset(
    {"ubuntu-latest", "ubuntu-24.04", "ubuntu-22.04", "windows-latest", "macos-latest"}
)

GATE_WORKFLOW: typ.Final = "ci.yml"
TRUNK_REFERENCE: typ.Final = "refs/heads/main"

#: The short name of the branch `TRUNK_REFERENCE` names. Both spellings
#: are needed: a step's guard compares the full ref, a trigger's filter
#: lists the short name, and the reachability contract reads one against
#: the other.
TRUNK_BRANCH: typ.Final = "main"

#: The label a `runs-on` expression yields when neither reader below can
#: name a runner it selects. Returning an empty tuple instead left
#: `Job.declares_a_runner` false, and every placement contract skips a job
#: that declares no runner, so `runs-on: ${{ matrix.runner }}` passed them
#: all by being unreadable. A sentinel is in no registry and in no hosted
#: set, so the same contracts refuse it: the reader fails closed.
UNREADABLE_RUNNER: typ.Final = "<unreadable runs-on expression>"

__all__ = [
    "BUILD_JOBS",
    "GATE_WORKFLOW",
    "GITHUB_HOSTED_LABELS",
    "TRUNK_BRANCH",
    "TRUNK_REFERENCE",
    "UNREADABLE_RUNNER",
    "build_job",
    "is_an_expression",
    "labels_in_expression",
    "workflow_named",
]


def workflow_named(workflows: tuple[Workflow, ...], name: str) -> Workflow:
    """Return the workflow called ``name``.

    Parameters
    ----------
    workflows : tuple[Workflow, ...]
        Every loaded workflow.
    name : str
        The document's file name.

    Returns
    -------
    Workflow
        The matching workflow.

    Examples
    --------
    >>> workflow_named(load_workflows(), GATE_WORKFLOW).name  # doctest: +SKIP
    'ci.yml'
    """
    for workflow in workflows:
        if workflow.name == name:
            return workflow
    message = f"{name} is missing from the workflow directory"
    raise AssertionError(message)


def build_job(workflows: tuple[Workflow, ...]) -> Job:
    """Return the repository's single build and test job.

    Parameters
    ----------
    workflows : tuple[Workflow, ...]
        Every loaded workflow.

    Returns
    -------
    Job
        The job named by `BUILD_JOBS`.

    Examples
    --------
    >>> build_job(load_workflows()).identifier  # doctest: +SKIP
    'build'
    """
    for workflow in workflows:
        for job in workflow.jobs:
            if job.qualified_name in BUILD_JOBS:
                return job
    message = f"none of {sorted(BUILD_JOBS)} is declared"
    raise AssertionError(message)


def is_an_expression(raw: str) -> bool:
    """Report whether ``raw`` selects its runner by expression.

    Parameters
    ----------
    raw : str
        A job's ``runs-on`` value as the YAML parser produced it.

    Returns
    -------
    bool
        Whether the value interpolates rather than naming a label.

    Examples
    --------
    >>> is_an_expression("ubuntu-latest")
    False
    >>> is_an_expression("${{ inputs.runner }}")
    True
    """
    return "${{" in raw


def labels_in_expression(raw: str) -> tuple[str, ...]:
    """Return the labels an expression can select, in the order written.

    Only the operands of `&&` and `||` are labels. A quoted literal
    elsewhere belongs to the condition, and reading it as a runner is
    how a valid event-keyed declaration came to be reported as naming an
    unregistered runner.

    An expression with no result arm at all falls back to every quoted
    literal. That form selects no label this reader can name, and a
    placement contract that sees no labels asserts nothing at all, which
    is a worse failure than naming one the job cannot reach.

    When neither reader finds a literal, the expression names its runner
    somewhere this module cannot follow, such as `${{ matrix.runner }}`.
    `UNREADABLE_RUNNER` is returned rather than nothing, because nothing
    reads as "declares no runner" and every placement contract skips such
    a job. The sentinel belongs to no hosted set and to no registry, so
    the contracts refuse it and say which job needs a reader instead.

    Parameters
    ----------
    raw : str
        A job's ``runs-on`` value.

    Returns
    -------
    tuple[str, ...]
        The labels, in the order they appear, or `UNREADABLE_RUNNER`.

    Examples
    --------
    >>> labels_in_expression(
    ...     "${{ github.event_name == 'pull_request'"
    ...     " && 'ubuntu-latest' || 'ubicloud-standard-2' }}"
    ... )
    ('ubuntu-latest', 'ubicloud-standard-2')
    >>> labels_in_expression("${{ 'ubuntu-latest' }}")
    ('ubuntu-latest',)
    >>> labels_in_expression("${{ matrix.runner }}")
    ('<unreadable runs-on expression>',)
    """
    arms = tuple(_RESULT_ARM.findall(raw))
    return arms or tuple(_ANY_LITERAL.findall(raw)) or (UNREADABLE_RUNNER,)
