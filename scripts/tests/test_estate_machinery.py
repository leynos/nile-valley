"""Distinguish committed infrastructure copies from consumer-owned checks."""

from pathlib import Path

import pytest
from plumbum import local

from scripts import estate_machinery as scan


def _commit() -> str:
    """Commit this temporary tree and return its full revision."""
    git = local["git"]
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
    return git("rev-parse", "HEAD").strip()


@pytest.fixture
def baseline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Commit a thin delegate beside application tests and documentation."""
    monkeypatch.chdir(tmp_path)
    local["git"]("init", "--quiet")
    for name, body in {
        "Makefile": "smoke:\n\t@khufu run create --application ghillie\n",
        "docs/example.sh": "helm upgrade example",
        "tests/test_chart.py": 'run(["helm", "template"])',
        "scripts/tests/test_checks.py": 'run(["kind", "create"])',
        "scripts/local_k8s/unittests/conftest.py": "pass",
        "scripts/report.py": 'print("helm upgrade example")',
        "charts/values.yaml": "kind: Deployment",
        "scripts/check.sh": "# kind create cluster\necho helm",
    }.items():
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
    return _commit()


@pytest.mark.parametrize(
    ("name", "body", "reason"),
    [
        (
            "scripts/chart.py",
            'subprocess.run("helm upgrade app chart", shell=True)',
            "command",
        ),
        ("preview.mk", "preview:\n\t$(HELM) upgrade chart", "command"),
        ("Makefile", "deploy:\n\t@helm upgrade hidden-value", "command"),
        ("scripts/setup.sh", "set -e; kind create cluster", "command"),
        ("scripts/build.py", 'subprocess.run(["podman", "build"])', "command"),
        ("scripts/probe.py", 'local["kubectl"]("get", "pods")', "command"),
        (".github/workflows/test.yml", "  run: helm install chart", "command"),
        (
            "infra/operator.yaml",
            "apiVersion: postgresql.cnpg.io/v1\nkind: Cluster",
            "operator",
        ),
        ("deploy/valkey.yml", "apiVersion: hyperspike.io/v1\nkind: Valkey", "operator"),
        ("scripts/local_k8s/orchestration.py", "pass", "module"),
        ("vendor/khufu/platform/lock.py", "pass", "module"),
    ],
)
def test_candidate_only(baseline: str, name: str, body: str, reason: str) -> None:
    """An introduced copy fails at its own commit without revealing source."""
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)
    proposed = _commit()
    assert scan.findings(baseline) == ()
    assert scan.findings(proposed) == ((name, reason),)


@pytest.mark.parametrize("value", ["HEAD", "0" * 40, "a" * 40, "--all"])
def test_bad_candidate(baseline: str, value: str) -> None:
    """Missing and moving references cannot accidentally pass."""
    with pytest.raises(scan.ScanError):
        scan.findings(value)


def test_oversize(baseline: str) -> None:
    """An unreadable policy input cannot silently shrink coverage."""
    Path("scripts/check.sh").write_bytes(b"#" * (scan.MAX_BYTES + 1))
    with pytest.raises(scan.ScanError):
        scan.findings(_commit())
