"""Challenge the four-application matrix with incomplete and stale evidence."""

import tomllib
from dataclasses import replace
from itertools import combinations, product
from pathlib import Path

import pytest

from scripts import estate_matrix as matrix

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def candidate() -> matrix.Candidate:
    """Bind the real source inventory to a synthetic test build."""
    with (ROOT / "validation-estate.toml").open("rb") as stream:
        inventory = tomllib.load(stream)["candidate"]
    return matrix.Candidate(
        "1" * 40,
        "2" * 64,
        "3" * 64,
        "4" * 64,
        inventory["fixtures"]["revision"],
        inventory["fixtures"]["schema_sha256"],
        inventory["fixtures"]["bundle_sha256"],
        tuple(sorted(inventory["consumers"].items())),
    )


def test_every_change(candidate: matrix.Candidate) -> None:
    """Contract-only evidence is never a full qualification run."""
    work = matrix.schedule(shared=False)
    assert {row.apps[0] for row in work} == set(dict(candidate.consumers))
    assert {row.suite for row in work} == {"contract"}
    assert len(work) == 4
    reports = [matrix.Receipt(candidate, case, "passed", True) for case in work]
    with pytest.raises(matrix.Incomplete):
        matrix.verify(candidate, reports)


def test_matrix_coverage(candidate: matrix.Candidate) -> None:
    """Require all four cold runs and one shared reconciliation."""
    work = matrix.schedule(shared=True)
    apps = set(dict(candidate.consumers))
    smoke = [case for case in work if case.suite == "smoke"]
    assert {case.apps for case in smoke} == {(name,) for name in apps}
    assert all(case.mode == "disposable" for case in smoke)
    shared = [case for case in work if len(case.apps) > 1]
    assert len(shared) == 1
    assert set(shared[0].apps) == apps
    assert shared[0].ingress and shared[0].mode == "reused"


def test_pairwise_combinations() -> None:
    """Observe every pair of capability, mode and fixed service profile."""
    work = matrix.schedule(shared=True)
    services = {
        "episodic": "postgres",
        "corbusier": "postgres+cache",
        "wildside": "none",
        "ghillie": "postgres+cache",
    }
    observations = {
        (case.mode, case.ingress, services[app])
        for case in work
        if case.suite != "contract"
        for app in case.apps
    }
    axes = (("disposable", "reused"), (True, False), set(services.values()))
    for left, right in combinations(range(3), 2):
        assert {(row[left], row[right]) for row in observations} == set(
            product(axes[left], axes[right])
        )


def test_explicit_exclusions(candidate: matrix.Candidate) -> None:
    """The reported exclusions must be the exact complement of scheduled cells."""
    work = matrix.schedule(shared=True)
    apps = set(dict(candidate.consumers))
    seen = {
        (app, case.suite, case.mode, case.ingress)
        for case in work
        if case.suite != "contract"
        for app in case.apps
    }
    universe = set(
        product(apps, ("smoke", "integration"), ("disposable", "reused"), (True, False))
    )
    assert set(matrix.exclusions()) == universe - seen
    assert seen and matrix.exclusions()


def test_serial_success(candidate: matrix.Candidate) -> None:
    """Each receipt opens exactly one subsequent slot."""
    work = matrix.schedule(shared=True)
    reports = []
    for case in work:
        assert matrix.next_case(candidate, reports) == case
        reports.append(matrix.Receipt(candidate, case, "passed", True))
    assert matrix.next_case(candidate, reports) is None
    matrix.verify(candidate, reports)
    for index in range(len(work)):
        with pytest.raises(matrix.Incomplete):
            matrix.verify(candidate, reports[:index] + reports[index + 1 :])
    with pytest.raises(matrix.Incomplete):
        matrix.verify(candidate, reports + reports[:1])


@pytest.mark.parametrize(
    "field",
    [
        "revision",
        "wheel",
        "platform",
        "release_lock",
        "fixture_revision",
        "fixture_schema",
        "fixtures",
        "consumers",
    ],
)
def test_stale_identity(candidate: matrix.Candidate, field: str) -> None:
    """An earlier build or different consumer cannot supply evidence."""
    changed = "a" * len(getattr(candidate, field))
    if field == "consumers":
        changed = tuple((name, "a" * 40) for name, _ in candidate.consumers)
    stale = replace(candidate, **{field: changed})
    report = matrix.Receipt(stale, matrix.schedule(shared=True)[0], "passed", True)
    with pytest.raises(matrix.Incomplete):
        matrix.next_case(candidate, [report])


@pytest.mark.parametrize(
    ("status", "clean"),
    [
        ("failed", True),
        ("blocked", True),
        ("skipped", True),
        ("not_requested", True),
        ("passed", False),
        ("passed", 1),
    ],
)
def test_bad_result(candidate: matrix.Candidate, status: str, clean: bool) -> None:
    """A missing cleanup confirmation or non-pass cannot free a slot."""
    report = matrix.Receipt(candidate, matrix.schedule(shared=True)[0], status, clean)
    with pytest.raises(matrix.Incomplete):
        matrix.next_case(candidate, [report])
