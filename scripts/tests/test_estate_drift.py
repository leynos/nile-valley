"""Exercise drift checks against real committed consumer declarations."""

from pathlib import Path

import pytest
from plumbum import local

from scripts import estate_drift as drift

TOOLCHAIN = f"""
[toolchain]
distribution = "khufu-cli"
version = "1.2.3"
wheel_sha256 = "{"a" * 64}"
release_lock_sha256 = "{"b" * 64}"
"""


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Commit a small consumer and supply a controlled lock observation."""
    git = local["git"]["-C", str(tmp_path)]
    git("init", "--quiet")
    (tmp_path / ".khufu.toml").write_text(
        'application = "ghillie"\nschema_version = 1\n'
    )
    (tmp_path / "workspace.toml").write_text(TOOLCHAIN)
    git("add", ".")
    git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-qm",
        "witness",
    )
    revision = git("rev-parse", "HEAD").strip()
    (tmp_path / "estate.toml").write_text(
        f'''[approved]
contract_schema = 1
platform_lock_sha256 = "{"c" * 64}"
platform_fingerprint = "{"d" * 64}"
[approved.consumers]
ghillie = "{revision}"
episodic = "{"e" * 40}"
corbusier = "{"f" * 40}"
wildside = "{"1" * 40}"
'''
        + TOOLCHAIN.replace("[toolchain]", "[approved.toolchain]")
    )
    (tmp_path / "config.json").write_text("{}")
    monkeypatch.setattr(drift, "_observe", lambda _: ("c" * 64, "d" * 64))
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _check(root: Path, bootstrap: str = "workspace.toml") -> None:
    """Run the same comparison as a matrix job for Ghillie."""
    drift.check(root / "estate.toml", "ghillie", bootstrap, root / "config.json")


def test_committed_inputs(checkout: Path) -> None:
    """A later uncommitted edit cannot substitute inputs for the recorded commit."""
    (checkout / "workspace.toml").write_text("invalid")
    _check(checkout)


@pytest.mark.parametrize(
    ("observed", "expected"),
    [
        ("1.2.3", "1.2.4"),
        ("a" * 64, "2" * 64),
        ("b" * 64, "3" * 64),
        ("c" * 64, "4" * 64),
        ("d" * 64, "5" * 64),
        ("contract_schema = 1", "contract_schema = 2"),
    ],
)
def test_divergence(checkout: Path, observed: str, expected: str) -> None:
    """A single mismatch must identify the approved value."""
    file = checkout / "estate.toml"
    file.write_text(file.read_text().replace(observed, expected))
    with pytest.raises(drift.DriftError) as error:
        _check(checkout)
    assert expected.split(" = ")[-1] in str(error.value)
    assert observed not in str(error.value)


def test_wrong_revision(checkout: Path) -> None:
    """Pin equality alone cannot qualify a different checkout."""
    file = checkout / "estate.toml"
    revision = local["git"]("-C", str(checkout), "rev-parse", "HEAD").strip()
    file.write_text(file.read_text().replace(revision, "2" * 40))
    with pytest.raises(drift.DriftError, match="2" * 40):
        _check(checkout)


def test_absent_approval(checkout: Path) -> None:
    """The real candidate manifest cannot authorize adoption."""
    file = checkout / "estate.toml"
    file.write_bytes(
        (Path(__file__).resolve().parents[2] / "validation-estate.toml").read_bytes()
    )
    with pytest.raises(drift.DriftError, match="approval"):
        _check(checkout)


@pytest.mark.parametrize(
    "path", ["missing.toml", "../danger", "/tmp/file", "HEAD:secret"]
)
def test_missing_or_invalid_bootstrap(checkout: Path, path: str) -> None:
    """A malformed bootstrap must never expose raw Git errors."""
    with pytest.raises(drift.DriftError, match="bootstrap") as error:
        _check(checkout, path)
    assert path not in str(error.value)


def test_cli_refuses_unapproved_estate(
    checkout: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The CI entry point must exit nonzero before probing a candidate."""
    import sys

    file = checkout / "estate.toml"
    file.write_text("[candidate]")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "estate_drift.py",
            str(file),
            "ghillie",
            "workspace.toml",
            "config.json",
        ],
    )
    with pytest.raises(SystemExit, match="No approval"):
        drift.main()


@pytest.mark.parametrize("value", ['"latest"', '"1.2"', '"1.2.3+local"'])
def test_floating_baseline(checkout: Path, value: str) -> None:
    """Reject mutable and unapproved version forms before comparison."""
    file = checkout / "estate.toml"
    file.write_text(file.read_text().replace('"1.2.3"', value))
    with pytest.raises(drift.DriftError, match="approved release version"):
        _check(checkout)
