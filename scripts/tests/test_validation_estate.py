"""Check candidate provenance before the first Khufu release exists."""

import hashlib
import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures" / "platform"
CONSUMERS = {"episodic", "ghillie", "wildside", "corbusier"}


def _verify_candidate(document: dict) -> None:
    """Check that the inventory can seed a checkout without authorizing one."""
    assert set(document) == {"candidate"}, "unexpected approval or release"
    candidate = document["candidate"]
    assert set(candidate) == {"consumers", "fixtures"}, "unexpected candidate field"
    revisions = candidate["consumers"]
    assert set(revisions) == CONSUMERS, "incomplete estate"
    fixtures = candidate["fixtures"]
    assert set(fixtures) == {"revision", "bundle_sha256", "schema_sha256"}
    for revision in (*revisions.values(), fixtures["revision"]):
        assert re.fullmatch("[0-9a-f]{40}", revision), "mutable reference"
        assert int(revision, 16), "null revision"
    for field, filename in (
        ("bundle_sha256", "shared-fixtures.json"),
        ("schema_sha256", "shared-fixtures.schema.json"),
    ):
        digest = hashlib.sha256((FIXTURES / filename).read_bytes()).hexdigest()
        assert fixtures[field] == digest, f"drift in {field}"


@pytest.fixture
def estate() -> dict:
    """Read a fresh inventory for each independent fault injection."""
    with (ROOT / "validation-estate.toml").open("rb") as stream:
        return tomllib.load(stream)


def test_current_estate(estate: dict) -> None:
    """Require the unmodified estate to agree with the renderer inputs."""
    _verify_candidate(estate)


def test_no_approval(estate: dict) -> None:
    """A second table must not silently introduce an approved release."""
    estate["approved"] = {}
    with pytest.raises(AssertionError, match="unexpected approval"):
        _verify_candidate(estate)


@pytest.mark.parametrize("name", sorted(CONSUMERS))
def test_missing_consumer(estate: dict, name: str) -> None:
    """Each application is necessary even when the remaining pins are valid."""
    del estate["candidate"]["consumers"][name]
    with pytest.raises(AssertionError, match="incomplete estate"):
        _verify_candidate(estate)


@pytest.mark.parametrize("field", ["bundle_sha256", "schema_sha256"])
def test_fixture_drift(estate: dict, field: str) -> None:
    """A changed digest must identify the mismatched input."""
    fixtures = estate["candidate"]["fixtures"]
    fixtures[field] = f"{int(fixtures[field], 16) ^ 1:064x}"
    with pytest.raises(AssertionError, match=f"drift in {field}"):
        _verify_candidate(estate)


def test_floating_revision(estate: dict) -> None:
    """A moving branch cannot replace a reproducible checkout."""
    estate["candidate"]["consumers"]["ghillie"] = "main"
    with pytest.raises(AssertionError, match="mutable reference"):
        _verify_candidate(estate)
