"""Unit tests for provision_cluster."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts._infra_k8s import TofuResult
from scripts._provision_cluster_flow import export_cluster_outputs, provision_cluster
from scripts._provision_cluster_inputs import (
    ProvisionInputs,
    RawProvisionInputs,
    build_backend_config,
    build_tfvars,
    resolve_provision_inputs,
)


def _make_inputs(tmp_path: Path, **overrides: object) -> ProvisionInputs:
    """Build a ProvisionInputs with valid defaults, applying any overrides."""
    defaults: dict[str, object] = {
        "cluster_name": "preview-1",
        "environment": "preview",
        "region": "nyc1",
        "kubernetes_version": "1.33.1-do.3",
        "node_pools": json.dumps(
            [
                {
                    "name": "default",
                    "size": "s-2vcpu-2gb",
                    "node_count": 2,
                    "auto_scale": False,
                    "min_nodes": 2,
                    "max_nodes": 2,
                }
            ]
        ),
        "spaces_bucket": "nile-valley-tofu-state",
        "spaces_region": "nyc3",
        "spaces_access_key": "access",
        "spaces_secret_key": "secret",
        "runner_temp": tmp_path,
        "github_env": tmp_path / "env",
        "dry_run": True,
    }
    defaults.update(overrides)
    return ProvisionInputs(**defaults)


def test_build_backend_config(tmp_path: Path) -> None:
    """The backend endpoint follows the region and the state key the cluster."""
    inputs = _make_inputs(tmp_path)
    backend = build_backend_config(inputs)
    assert backend.endpoint == "https://nyc3.digitaloceanspaces.com", (
        "Expected Spaces endpoint to match region"
    )
    assert backend.state_key == "clusters/preview-1/terraform.tfstate", (
        "Expected state key to include cluster name"
    )


def test_build_tfvars_includes_node_pools(tmp_path: Path) -> None:
    """tfvars carry the cluster name and the node pools as a list."""
    inputs = _make_inputs(tmp_path)
    tfvars = build_tfvars(inputs)
    assert tfvars["cluster_name"] == "preview-1", (
        "Expected cluster_name to be written to tfvars"
    )
    assert isinstance(tfvars["node_pools"], list), (
        "Expected node_pools to be a list in tfvars"
    )


def test_resolve_provision_inputs_cli_override(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A cluster name passed on the CLI overrides the CLUSTER_NAME variable."""
    monkeypatch.setenv("CLUSTER_NAME", "env-name")
    monkeypatch.setenv("ENVIRONMENT", "preview")
    monkeypatch.setenv("REGION", "nyc1")
    monkeypatch.setenv("SPACES_ACCESS_KEY", "access")
    monkeypatch.setenv("SPACES_SECRET_KEY", "secret")
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("GITHUB_ENV", str(tmp_path / "env"))

    inputs = resolve_provision_inputs(RawProvisionInputs(cluster_name="cli-name"))
    assert inputs.cluster_name == "cli-name", "CLI override should win"


def test_provision_cluster_dry_run_skips_apply(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Dry-run provisioning succeeds without applying and returns no outputs."""
    inputs = _make_inputs(tmp_path, dry_run=True)
    backend = build_backend_config(inputs)
    tfvars = build_tfvars(inputs)
    calls: list[str] = []

    def fake_init(*_args: object, **_kwargs: object) -> TofuResult:
        """Record an init call and return a successful result."""
        calls.append("init")
        return TofuResult(success=True, stdout="", stderr="", return_code=0)

    def fake_plan(*_args: object, **_kwargs: object) -> TofuResult:
        """Record a plan call and return a successful result."""
        calls.append("plan")
        return TofuResult(success=True, stdout="", stderr="", return_code=0)

    def fake_apply(*_args: object, **_kwargs: object) -> TofuResult:
        """Record an apply call and return a successful result."""
        calls.append("apply")
        return TofuResult(success=True, stdout="", stderr="", return_code=0)

    monkeypatch.setattr("scripts._provision_cluster_flow.tofu_init", fake_init)
    monkeypatch.setattr("scripts._provision_cluster_flow.tofu_plan", fake_plan)
    monkeypatch.setattr("scripts._provision_cluster_flow.tofu_apply_saved", fake_apply)

    success, outputs = provision_cluster(inputs, backend, tfvars)
    assert success is True, "Expected dry-run provision to succeed"
    assert outputs == {}, "Expected no outputs in dry-run mode"
    assert "apply" not in calls, "Dry-run should skip apply"


def test_provision_cluster_apply_success(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A successful apply returns the cluster outputs."""
    inputs = _make_inputs(tmp_path, dry_run=False)
    backend = build_backend_config(inputs)
    tfvars = build_tfvars(inputs)

    monkeypatch.setattr(
        "scripts._provision_cluster_flow.tofu_init",
        lambda *_args, **_kwargs: TofuResult(
            success=True,
            stdout="",
            stderr="",
            return_code=0,
        ),
    )
    monkeypatch.setattr(
        "scripts._provision_cluster_flow.tofu_plan",
        lambda *_args, **_kwargs: TofuResult(
            success=True,
            stdout="",
            stderr="",
            return_code=0,
        ),
    )
    monkeypatch.setattr(
        "scripts._provision_cluster_flow.tofu_apply_saved",
        lambda *_args, **_kwargs: TofuResult(
            success=True,
            stdout="",
            stderr="",
            return_code=0,
        ),
    )
    monkeypatch.setattr(
        "scripts._provision_cluster_flow.tofu_output",
        lambda *_args, **_kwargs: {"cluster_id": {"value": "abc"}},
    )

    success, outputs = provision_cluster(inputs, backend, tfvars)
    assert success is True, "Expected provision to succeed"
    assert outputs["cluster_id"]["value"] == "abc", (
        "Expected cluster_id output to be populated"
    )


def test_export_cluster_outputs_writes_kubeconfig(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Cluster outputs are exported to the env file, with secrets masked."""
    inputs = _make_inputs(tmp_path)
    env_file = inputs.github_env
    masked: list[str] = []

    monkeypatch.setattr("scripts._provision_cluster_flow.mask_secret", masked.append)

    export_cluster_outputs(
        inputs,
        {
            "cluster_id": "abc",
            "endpoint": "https://kube",
            "kubeconfig": "line1\nline2",
        },
    )

    content = env_file.read_text(encoding="utf-8")
    assert "CLUSTER_ID=abc" in content, "Expected cluster ID to be exported"
    assert "KUBECONFIG_RAW<<" in content, "Expected kubeconfig to export multiline"
    assert masked, "Expected secrets to be masked"


def test_every_state_command_uses_the_selected_backend(tmp_path: Path) -> None:
    """A custom bucket and credential pair survive the entire apply flow."""
    from unittest.mock import patch

    inputs = _make_inputs(tmp_path, dry_run=False, spaces_bucket="custom")
    backend = build_backend_config(inputs)
    with patch("scripts._infra_k8s_tofu.subprocess.run") as run:
        run.return_value.returncode = 0
        run.return_value.stdout = '{"resource_changes": []}'
        assert provision_cluster(inputs, backend, build_tfvars(inputs))[0]

    assert [call.args[0][1] for call in run.call_args_list] == [
        "init",
        "plan",
        "show",
        "apply",
        "output",
    ]
    assert "-backend-config=bucket=custom" in run.call_args_list[0].args[0]
    _, planned, reviewed, applied, _ = run.call_args_list
    plan = next(arg[5:] for arg in planned.args[0] if arg.startswith("-out="))
    assert reviewed.args[0] == ["tofu", "show", "-json", plan]
    assert applied.args[0] == ["tofu", "apply", "-input=false", plan]
    assert not Path(plan).parent.exists()
    for call in run.call_args_list:
        env = call.kwargs["env"]
        assert env["AWS_ACCESS_KEY_ID"] == "access"
        assert env["AWS_SECRET_ACCESS_KEY"] == "secret"


@pytest.mark.parametrize(
    "document",
    [
        "invalid",
        "{}",
        '{"resource_changes":[{"change":{"actions":["delete","create"]}}]}',
    ],
)
def test_refused_plan_is_removed_without_apply(tmp_path: Path, document: str) -> None:
    """An unreadable plan or replacement cannot enter the apply path."""
    from unittest.mock import patch

    inputs = _make_inputs(tmp_path, dry_run=False)
    with patch("scripts._infra_k8s_tofu.subprocess.run") as run:
        run.return_value.returncode = 0
        run.return_value.stdout = document
        assert not provision_cluster(inputs, build_backend_config(inputs), {})[0]
    assert [call.args[0][1] for call in run.call_args_list] == ["init", "plan", "show"]
    assert not Path(run.call_args.args[0][-1]).parent.exists()
