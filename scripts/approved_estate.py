"""Decode the approved comparison fields shared by estate CI jobs."""

import re
import tomllib
from pathlib import Path

APPLICATIONS = {"episodic", "ghillie", "wildside", "corbusier"}
PIN_FIELDS = {"distribution", "version", "wheel_sha256", "release_lock_sha256"}


class DriftError(Exception):
    """Report only trusted baseline values to the matrix operator."""


def _digest(value: object, size: int = 64) -> bool:
    """Require a full nonzero identifier, for example a 40-digit Git revision."""
    return isinstance(value, str) and bool(
        re.fullmatch(r"[a-f0-9]{%d}" % size, value) and int(value, 16)
    )


def _check_toolchain(pins: dict) -> None:
    """Only exact Khufu release pins can be compared."""
    if set(pins) != PIN_FIELDS or pins["distribution"] != "khufu-cli":
        raise DriftError("Invalid approved toolchain")
    number = r"(?:0|[1-9][0-9]*)"
    if not re.fullmatch(
        rf"{number}\.{number}\.{number}(?:rc{number})?", pins["version"]
    ):
        raise DriftError("Invalid approved release version")


def _check_revisions(baseline: dict) -> None:
    """Require every matrix member to name a full immutable commit."""
    consumers = baseline["consumers"]
    if set(consumers) != APPLICATIONS or not all(
        _digest(value, 40) for value in consumers.values()
    ):
        raise DriftError("Invalid approved consumer revisions")


def read_approval(estate: Path) -> dict:
    """Require the complete comparison inputs before touching a checkout."""
    baseline = tomllib.loads(estate.read_text(encoding="utf-8")).get("approved")
    if not isinstance(baseline, dict):
        raise DriftError("No approval recorded in the estate")
    pins = baseline["toolchain"]
    _check_revisions(baseline)
    _check_toolchain(pins)
    schema = baseline["contract_schema"]
    if type(schema) is not int or schema < 1:
        raise DriftError("Invalid approved contract schema")
    _check_digests(pins, baseline)
    return baseline


def _check_digests(pins: dict, baseline: dict) -> None:
    """Check all four immutable comparison digests."""
    for value in (
        pins["wheel_sha256"],
        pins["release_lock_sha256"],
        baseline["platform_lock_sha256"],
        baseline["platform_fingerprint"],
    ):
        if not _digest(value):
            raise DriftError("Invalid approved digest")
