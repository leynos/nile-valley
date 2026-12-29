"""Verify the offline fixture contract and its credential-safe diagnostics."""

from __future__ import annotations

import hashlib
import json
import secrets
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from scripts import validate_shared_fixtures as fixtures


@pytest.mark.parametrize(
    "filename", ["shared-fixtures.json", "shared-fixtures.schema.json"]
)
@given(data=st.data())
def test_canonical_permutations(filename: str, data: st.DataObject) -> None:
    """Changing insertion order preserves the exact source bytes and fingerprint."""
    raw = (fixtures.PLATFORM / filename).read_bytes()
    shuffled = json.loads(
        raw, object_pairs_hook=lambda pairs: dict(data.draw(st.permutations(pairs)))
    )
    encoded = fixtures.canonical(shuffled)
    assert encoded == raw
    assert hashlib.sha256(encoded).digest() == hashlib.sha256(raw).digest()


def test_utf8_contract() -> None:
    """Preserve literal UTF-8 and Unicode code-point order in nested objects."""
    assert (
        fixtures.canonical({"é": {"α": 1, "a": []}}) == '{"é":{"a":[],"α":1}}'.encode()
    )


@pytest.fixture
def copy_inputs(tmp_path: Path) -> Path:
    """Keep the original bytes intact when constructing negative cases."""
    for name in ("shared-fixtures.json", "shared-fixtures.schema.json"):
        (tmp_path / name).write_bytes((fixtures.PLATFORM / name).read_bytes())
    return tmp_path / "shared-fixtures.json"


@pytest.mark.parametrize("module", ["cnpg", "valkey"])
@pytest.mark.parametrize(
    "mutation",
    [
        ("operator/version", "0.0.99", "/operator/version"),
        ("resource/apiVersion", "valkey.io/v1alpha1", "/resource/apiVersion"),
        ("resource/kind", None, "/resource"),
        ("resource/metadata/namespace", None, "/resource/metadata"),
        ("resource/metadata/name", 7, "/resource/metadata/name"),
        ("resource/spec/password", "canary", "/resource/spec"),
        (
            "resource/spec/resources/limits/cpu",
            "canary",
            "/resource/spec/resources/limits/cpu",
        ),
    ],
)
def test_invalid_resource(
    module: str,
    mutation: tuple[str, str | int | None, str],
    copy_inputs: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Only known path components may reach the diagnostic stream."""
    path, replacement, pointer = mutation
    canary = secrets.token_hex(16)
    document = json.loads(copy_inputs.read_bytes())
    target = document[module]
    *parents, field = path.split("/")
    for parent in parents:
        target = target[parent]
    if replacement is None:
        del target[field]
    else:
        target[field] = canary if replacement == "canary" else replacement
    copy_inputs.write_bytes(fixtures.canonical(document))
    assert fixtures.main(copy_inputs.parent) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert canary not in output.err
    assert output.err == f"Invalid fixture at /{module}{pointer}\n"


@pytest.mark.parametrize("value", [b"3.0", b"3e0", b"NaN", b"Infinity", b"true"])
def test_invalid_counts(copy_inputs: Path, value: bytes) -> None:
    """Reject floats even when JSON Schema would treat them as integers."""
    raw = copy_inputs.read_bytes()
    copy_inputs.write_bytes(raw.replace(b'"instances":3', b'"instances":' + value))
    assert fixtures.main(copy_inputs.parent) == 1


@pytest.mark.parametrize(
    "name", ["shared-fixtures.json", "shared-fixtures.schema.json"]
)
@pytest.mark.parametrize("damage", ["missing", "extra-newline", "invalid", "duplicate"])
def test_source_corruption(copy_inputs: Path, name: str, damage: str) -> None:
    """Malformed inputs cannot produce a successful digest receipt."""
    path = copy_inputs.with_name(name)
    raw = path.read_bytes()
    if damage == "missing":
        path.unlink()
    elif damage == "invalid":
        path.write_bytes(b"\xff")
    elif damage == "duplicate":
        path.write_bytes(b'{"$id":"shadow",' + raw[1:])
    else:
        path.write_bytes(raw + b"\n")
    assert fixtures.main(copy_inputs.parent) == 1


def test_bundle_version(copy_inputs: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Refuse an unsupported contract before a renderer consumes it."""
    document = json.loads(copy_inputs.read_bytes())
    document["schema_version"] = "2.0.0"
    copy_inputs.write_bytes(fixtures.canonical(document))
    assert fixtures.main(copy_inputs.parent) == 1
    assert capsys.readouterr().err == "Invalid fixture at /schema_version\n"


def test_current_source(capsys: pytest.CaptureFixture[str]) -> None:
    """Emit the actual SHA-256 receipts only after verifying both inputs."""
    assert fixtures.main() == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[1] for line in lines] == [
        "shared-fixtures.json",
        "shared-fixtures.schema.json",
    ]
    for line in lines:
        digest, name = line.split()
        assert (
            digest
            == hashlib.sha256((fixtures.PLATFORM / name).read_bytes()).hexdigest()
        )


@pytest.mark.parametrize(("name", "pin"), [("cnpg", "0.26.1"), ("valkey", "0.0.60")])
def test_module_pin_drift(
    name: str, pin: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Changing an HCL pin alone must invalidate an otherwise valid bundle."""
    modules = fixtures.PLATFORM.parents[1] / "infra" / "modules"
    for module in ("cnpg", "valkey"):
        (tmp_path / module).mkdir()
        for path in (modules / module).glob("variables-*.tf"):
            (tmp_path / module / path.name).write_bytes(path.read_bytes())
    changed = tmp_path / name / "variables-core.tf"
    changed.write_text(changed.read_text().replace(pin, "0.0.999"))
    assert fixtures.main(modules=tmp_path) == 1
    assert capsys.readouterr().err == f"Invalid fixture at /{name}/operator/version\n"
