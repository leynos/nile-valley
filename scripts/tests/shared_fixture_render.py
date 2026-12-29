"""Run explicit render-only checks with real OpenTofu and private module copies.

Run `make shared-fixture-render-test`. The ordinary script suite needs no
provider downloads. No plan, apply, cluster or cloud credentials are required.
"""

from __future__ import annotations

import base64
import json
import secrets
from pathlib import Path

import pytest
from plumbum import local

from scripts import validate_shared_fixtures as fixtures


def _matches(module: Path, manifest: str, canary: str, field: str) -> bool:
    """Compare rendered YAML to the fixture and expose only a match bit."""
    # The manifests map is sensitive. Never return the map or any of its
    # members to the test process, even on an assertion failure.
    fixture = f'jsondecode(file("../../../fixtures/platform/shared-fixtures.json")).{module.name}'
    resource = f'local.rendered_manifests["{manifest}"]'
    # Prove the private input reached OpenTofu and inspect only the shared
    # resource. ExternalSecret references are intentionally outside this check.
    expression = (
        "nonsensitive("
        f'var.{field} == "{canary}" && '
        f'!strcontains({resource}, "{canary}") && '
        f'!strcontains({resource}, base64encode("{canary}")) && '
        f"yamldecode({resource}) == "
        f"merge({fixture}.resource,{{metadata=merge({fixture}.resource.metadata,"
        "{labels=local.cluster_labels})}) && "
        f"{fixture}.operator == "
        "{repository=local.flux_helm_repository_manifest.spec.url,"
        "chart=local.flux_helmrelease_manifest.spec.chart.spec.chart,"
        "version=local.flux_helmrelease_manifest.spec.chart.spec.version})"
    )
    with local.cwd(str(module)):
        console = local["tofu"]["console", "-no-color"] << (expression + "\n")
        status, stdout, stderr = console.run(retcode=None)
    encoded = base64.b64encode(canary.encode()).decode()
    if any(
        value in stream for value in (canary, encoded) for stream in (stdout, stderr)
    ):
        pytest.fail("Private reference escaped the console comparison")
    if status:
        pytest.fail(f"{module.name} OpenTofu console exited {status}")
    return stdout.strip() == "true"


@pytest.mark.parametrize(
    ("name", "manifest"),
    [
        ("cnpg", "platform/databases/nile-valley-pg-cluster.yaml"),
        ("valkey", "platform/redis/valkey-cluster.yaml"),
    ],
)
def test_default_render(name: str, manifest: str, tmp_path: Path) -> None:
    """Check all shared leaves and prove the renderer consumes the local copy."""
    assert fixtures.main() == 0
    source = fixtures.PLATFORM.parents[1] / "infra" / "modules" / name
    module = tmp_path / "infra" / "modules" / name
    module.mkdir(parents=True)
    for path in source.glob("*.tf"):
        (module / path.name).write_bytes(path.read_bytes())
    bundle = tmp_path / "fixtures" / "platform" / "shared-fixtures.json"
    bundle.parent.mkdir(parents=True)
    bundle.write_bytes((fixtures.PLATFORM / bundle.name).read_bytes())
    document = json.loads(bundle.read_bytes())
    canary = "databases/test/" + secrets.token_hex(16)
    field = "app_credentials_vault_path" if name == "cnpg" else "password_vault_path"
    (module / "control.auto.tfvars.json").write_text(json.dumps({field: canary}))
    with local.cwd(str(module)):
        status, _, _ = local["tofu"]["init", "-backend=false", "-input=false"].run(
            retcode=None
        )
    if status:
        pytest.fail(f"{name} OpenTofu init exited {status}")
    assert _matches(module, manifest, canary, field)

    # The second console invocation uses a deliberately isolated test mutation.
    # It must observe the new kind rather than a hard-coded local literal.
    document[name]["resource"]["kind"] = "SourceControl"
    bundle.write_bytes(fixtures.canonical(document))
    assert _matches(module, manifest, canary, field)

    # Both sides of the comparison read the mutated kind. Equality alone
    # would still pass if this synthetic reference leaked into the resource.
    document[name]["resource"]["kind"] = canary
    bundle.write_bytes(fixtures.canonical(document))
    assert not _matches(module, manifest, canary, field)
