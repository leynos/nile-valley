"""Challenge the retirement check with five independent Git repositories."""

from pathlib import Path

import pytest
from plumbum import local

from scripts import estate_retirement as retirement

MAKE = """local-k8s-up:
\tkhufu environment create --wait
local-k8s-down:
\tkhufu environment delete example --wait
local-k8s-logs:
\tkhufu logs get --job example --limit 5
local-k8s-status:
\tkhufu environment get example
"""


def _commit(repo: Path, path: str, data: str) -> str:
    """Record a fixture change at a real immutable source revision."""
    file = repo / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(data)
    git = local["git"]["-C", str(repo)]
    git("init", "--quiet")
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
        repo.name,
    )
    return git("rev-parse", "HEAD").strip()


@pytest.fixture
def pins(tmp_path: Path) -> dict[str, str]:
    """Bind four delegate fixtures and a separate Khufu package."""
    names = ("wildside", "corbusier", "episodic", "ghillie")
    revisions = {name: _commit(tmp_path / name, "Makefile", MAKE) for name in names}
    revisions["khufu"] = _commit(tmp_path / "khufu", "khufu/__init__.py", "pass")
    return revisions


@pytest.fixture
def repositories(tmp_path: Path) -> dict[str, Path]:
    """Resolve the five fixture repositories for a single scan."""
    return {name: tmp_path / name for name in retirement.MEMBERS}


@pytest.mark.parametrize(
    "change",
    [
        ("episodic", "scripts/local_k8s.py", "pass"),
        ("corbusier", "scripts/preview.sh", "k3d cluster create"),
        ("ghillie", "scripts/preview.py", 'run(["docker", "build"])'),
        ("wildside", "scripts/local_k8s/session.py", "pass"),
        ("episodic", "deploy/operator.yaml", "apiVersion: postgresql.cnpg.io/v1"),
        ("khufu", "khufu/worker.py", 'run(["python", "scripts/local_k8s.py"])'),
        ("khufu", "khufu/worker.py", "from scripts.local_k8s import up"),
        ("ghillie", "Makefile", MAKE.replace("khufu logs get", "echo")),
    ],
)
def test_one_survivor(
    repositories: dict, pins: dict, change: tuple[str, str, str]
) -> None:
    """Reject the changed commit and pass its original clean predecessor."""
    name, path, text = change
    candidate = pins | {name: _commit(repositories[name], path, text)}
    assert retirement.blockers(repositories, candidate) == (name,)
    assert retirement.blockers(repositories, pins) == ()


def test_missing_consumer(repositories: dict, pins: dict) -> None:
    """Omission cannot substitute for a clean scan."""
    del pins["ghillie"]
    with pytest.raises(retirement.ScanError):
        retirement.blockers(repositories, pins)


def test_missing_commit(repositories: dict, pins: dict) -> None:
    """An unavailable candidate cannot silently select another revision."""
    pins["episodic"] = "0" * 40
    with pytest.raises(retirement.ScanError):
        retirement.blockers(repositories, pins)


def test_shared_directory(repositories: dict, pins: dict) -> None:
    """A second mapping to an existing repository cannot create coverage."""
    repositories["episodic"] = repositories["ghillie"]
    with pytest.raises(retirement.ScanError):
        retirement.blockers(repositories, pins)
