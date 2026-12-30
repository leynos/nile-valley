"""Test retained consumer targets and the temporary selector policy."""

from pathlib import Path

import pytest
from plumbum import local

from scripts import estate_delegates as delegates

MAKE = """local-k8s-up:
\t@khufu environment create --wait
local-k8s-status:
\tkhufu environment get env_example
local-k8s-logs:
\tkhufu logs get --job job_example --limit 100
local-k8s-down:
\tkhufu environment delete env_example --wait
test:
\tuv run pytest
"""


def _commit(body: str) -> str:
    """Commit a Makefile without invoking any target."""
    Path("Makefile").write_text(body)
    git = local["git"]
    git("add", "Makefile")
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
    return git("rev-parse", "HEAD").strip()


@pytest.fixture
def baseline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Commit valid targets in a new local repository."""
    monkeypatch.chdir(tmp_path)
    local["git"]("init", "--quiet")
    return _commit(MAKE)


@pytest.mark.parametrize(
    ("part", "replacement", "target"),
    [
        ("--limit 100", "--follow", "logs"),
        ("--limit 100", "--limit 0", "logs"),
        ("--limit 100", "--limit 1 --follow", "logs"),
        ("khufu environment get", "uv run scripts/local_k8s.py status", "status"),
        ("local-k8s-up:", "local-k8s-up: build", "up"),
        ("environment create", "run create --app episodic", "up"),
        ("environment create", "environment create --app=ghillie", "up"),
        ("environment create", "run create; helm upgrade", "up"),
        ("environment create", "environment create --engine podman", "up"),
        ("environment create", "environment create $(shell kind version)", "up"),
        ("--limit 100", "--limit 100\n# note\n\thelm upgrade", "logs"),
        ("environment delete", "environment get", "down"),
        ("local-k8s-down:", "removed:", "down"),
        ("local-k8s-status:", "local-k8s-status:\n\tkind version", "status"),
    ],
)
def test_unfit_recipe(
    baseline: str,
    part: str,
    replacement: str,
    target: str,
) -> None:
    """Only the mutated target should be rejected at the proposed commit."""
    proposed = _commit(MAKE.replace(part, replacement))
    assert delegates.unfit_targets(baseline) == ()
    assert delegates.unfit_targets(proposed) == (target,)


@pytest.mark.parametrize("app", ["episodic", "ghillie", "wildside", "corbusier"])
def test_no_selectors(app: str) -> None:
    """Native configuration is independent of legacy defaults."""
    assert delegates.translate(app, {}, configured=True) == ()


def test_supported_pair() -> None:
    """Consume both obsolete selectors without generating provider flags."""
    selectors = {"LOCAL_K8S_ENGINE": "podman", "LOCAL_K8S_PROVIDER": "kind"}
    assert delegates.translate("episodic", selectors, configured=False) == ()


@pytest.mark.parametrize(
    ("app", "engine", "provider", "configured"),
    [
        ("episodic", "docker", "k3d", False),
        ("episodic", "podman", "k3d", False),
        ("episodic", "podman", "kind", True),
        ("episodic", "podman", None, False),
        ("episodic", None, "kind", False),
        ("ghillie", "podman", "kind", False),
    ],
)
def test_unsupported_selectors(
    app: str, engine: str | None, provider: str | None, configured: bool
) -> None:
    """Reject explicit legacy mismatches before submitting any work."""
    values = {"LOCAL_K8S_ENGINE": engine, "LOCAL_K8S_PROVIDER": provider}
    supplied = {k: v for k, v in values.items() if v is not None}
    with pytest.raises(ValueError):
        delegates.translate(app, supplied, configured=configured)
