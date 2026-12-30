"""Schedule serial CI obligations without launching or approving a release."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import product

APPS = ("corbusier", "episodic", "ghillie", "wildside")


class Incomplete(ValueError):
    """The matrix cannot advance with the available evidence."""


def _identifier(value: str, length: int) -> None:
    """Reject missing or floating evidence identities."""
    if not re.fullmatch(r"[a-f0-9]{%d}" % length, value) or not int(value, 16):
        raise Incomplete("Expected an immutable source or artefact identity")


@dataclass(frozen=True)
class Candidate:
    """Bind the entire run to immutable sources and SHA-256 artefact digests."""

    revision: str
    wheel: str
    platform: str
    release_lock: str
    fixture_revision: str
    fixture_schema: str
    fixtures: str
    consumers: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        """Require one full Git identity for each application in stable order."""
        if tuple(name for name, _ in self.consumers) != APPS:
            raise Incomplete("Expected the four sorted consumer revisions")
        for _, revision in self.consumers:
            _identifier(revision, 40)
        _identifier(self.revision, 40)
        _identifier(self.fixture_revision, 40)
        for digest in (
            self.wheel,
            self.platform,
            self.release_lock,
            self.fixture_schema,
            self.fixtures,
        ):
            _identifier(digest, 64)


@dataclass(frozen=True)
class Case:
    """A single runner request, including a possible joint application suite."""

    apps: tuple[str, ...]
    suite: str
    mode: str
    ingress: bool


@dataclass(frozen=True)
class Receipt:
    """Terminal observation supplied by the trusted CI report reader."""

    candidate: Candidate
    case: Case
    status: str
    clean: bool


def schedule(*, shared: bool) -> tuple[Case, ...]:
    """Return all contracts plus cold and reused cases for infrastructure changes."""
    contracts = tuple(Case((app,), "contract", "offline", False) for app in APPS)
    if not shared:
        return contracts
    smokes = tuple(Case((app,), "smoke", "disposable", False) for app in APPS)
    # The two single-app runs cover the mode/ingress pairs absent from
    # disposable smoke and the joint reconciliation run.
    return (
        contracts
        + smokes
        + (
            Case(("episodic",), "integration", "disposable", True),
            Case(("wildside",), "integration", "reused", False),
            Case(APPS, "integration", "reused", True),
        )
    )


def exclusions() -> tuple[tuple[str, str, str, bool], ...]:
    """List omitted live cells for each application's declared service profile."""
    cells = product(
        APPS, ("smoke", "integration"), ("disposable", "reused"), (False, True)
    )
    covered = {
        (app, case.suite, case.mode, case.ingress)
        for case in schedule(shared=True)
        for app in case.apps
    }
    return tuple(cell for cell in cells if cell not in covered)


def _require_receipt(candidate: Candidate, case: Case, report: Receipt) -> None:
    """Reject stale results, skipped checks and unresolved cleanup."""
    if report.candidate != candidate or report.case != case:
        raise Incomplete("Receipt does not match the candidate and next case")
    if report.status != "passed" or report.clean is not True:
        raise Incomplete("Expected a passing result and confirmed cleanup")


def next_case(candidate: Candidate, reports: Sequence[Receipt]) -> Case | None:
    """Return only the next qualification request after a verified prefix."""
    work = schedule(shared=True)
    if len(reports) > len(work):
        raise Incomplete("Extra receipts")
    for case, report in zip(work[: len(reports)], reports, strict=True):
        _require_receipt(candidate, case, report)
    return work[len(reports)] if len(reports) < len(work) else None


def verify(candidate: Candidate, reports: Sequence[Receipt]) -> None:
    """Require complete trusted evidence, without changing support status."""
    if next_case(candidate, reports) is not None:
        raise Incomplete("Outstanding qualification cases")
