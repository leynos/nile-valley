"""Run explicit render-only checks with real OpenTofu and private module copies.

Run `make shared-fixture-render-test`. The ordinary script suite needs no
provider downloads. No plan, apply, cluster or cloud credentials are required.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
import tempfile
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


def _stage(name: str, tmp_path: Path) -> tuple[Path, Path]:
    """Copy just the module and its pinned fixture to a disposable tree."""
    assert fixtures.main() == 0
    source = fixtures.PLATFORM.parents[1] / "infra" / "modules" / name
    module = tmp_path / "infra" / "modules" / name
    module.mkdir(parents=True)
    for path in source.glob("*.tf"):
        (module / path.name).write_bytes(path.read_bytes())
    bundle = tmp_path / "fixtures" / "platform" / "shared-fixtures.json"
    bundle.parent.mkdir(parents=True)
    bundle.write_bytes((fixtures.PLATFORM / bundle.name).read_bytes())
    return module, bundle


@pytest.mark.parametrize(
    ("name", "manifest"),
    [
        ("cnpg", "platform/databases/nile-valley-pg-cluster.yaml"),
        ("valkey", "platform/redis/valkey-cluster.yaml"),
    ],
)
def test_default_render(name: str, manifest: str, tmp_path: Path) -> None:
    """Check all shared leaves and prove the renderer consumes the local copy."""
    module, bundle = _stage(name, tmp_path)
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


# Evaluate in the module so that only predicate results cross the console
# boundary. Count occurrences as well as checking a particular leaf: a second
# copy anywhere, even in the approved Secret itself, invalidates isolation.
_PROBE = """
locals {
  probe_original = local.rendered_manifests
  probe_secret = yamldecode(local.probe_original[local.probe_path])
  probe_shared = yamldecode(local.probe_original[local.probe_resource])
  probe_forms = flatten([for value in values(local.probe_values) :
    [value, base64encode(value)]])
  probe_identity = [
    length(distinct(values(local.probe_values))) == length(local.probe_values),
    local.probe_shared.kind == local.probe_kind,
    local.probe_shared.metadata.name == local.probe_cluster,
    local.probe_shared.metadata.namespace == local.probe_namespace,
    local.probe_secret.apiVersion == "v1",
    local.probe_secret.kind == "Secret",
    local.probe_secret.metadata.name == local.probe_name,
    local.probe_secret.metadata.namespace == local.probe_namespace,
    length([for yaml in values(local.probe_original) : true if try(
      yamldecode(yaml).kind == "Secret" &&
      yamldecode(yaml).metadata.namespace == local.probe_namespace &&
      yamldecode(yaml).metadata.name == local.probe_name, false)]) == 1
  ]
  probe_leaf = [for secret in [
    local.probe_secret,
    merge(local.probe_secret, {data = {}, stringData = {}})
  ] : alltrue([for k,v in local.probe_values :
    try(secret.stringData[k] == v, false) ||
    try(secret.data[k] == base64encode(v), false)
  ])]
  probe_cases = concat([local.probe_original], [for candidate in local.probe_forms :
    merge(local.probe_original, {
      (local.probe_resource) = yamlencode(merge(local.probe_shared, {leak = candidate}))
    })
  ])
  probe_isolated = [for manifests in local.probe_cases :
    alltrue([for v in values(local.probe_values) :
      sum([for form in [v, base64encode(v)] :
        length(split(form, jsonencode(manifests))) - 1
      ]) == 1
    ])
  ]
  probe_result = concat([alltrue(local.probe_identity)], local.probe_leaf, local.probe_isolated)
}
"""


def _probe_inputs(name: str) -> tuple[dict[str, object], dict[str, str]]:
    """Supply private inline inputs and independently named Secret keys."""
    if name == "cnpg":
        return {
            "backup_enabled": True,
            "backup_destination_path": "s3://test-bucket/backups/",
            "backup_endpoint_url": "https://example.test",
            "eso_enabled": False,
        }, {
            "ACCESS_KEY_ID": "backup_s3_access_key_id",
            "SECRET_ACCESS_KEY": "backup_s3_secret_access_key",
        }
    return {"anonymous_auth": False, "eso_enabled": False}, {
        "password": "password_inline"
    }


def _credential_probe(name: str, root: Path) -> bool:
    """Check the approved leaf and every injected fault, returning a bit only."""
    module, bundle = _stage(name, root)
    resource = json.loads(bundle.read_bytes())[name]["resource"]
    variables, fields = _probe_inputs(name)
    if name == "cnpg":
        secret = "cnpg-s3-credentials"
        path = "platform/databases/s3-credentials-secret.yaml"
        shared = "platform/databases/nile-valley-pg-cluster.yaml"
    else:
        secret = "valkey-password"
        path = "platform/redis/password-secret.yaml"
        shared = "platform/redis/valkey-cluster.yaml"
    constants = {
        "path": path,
        "resource": shared,
        "name": secret,
        "namespace": resource["metadata"]["namespace"],
        "cluster": resource["metadata"]["name"],
        "kind": resource["kind"],
    }
    settings = [f"probe_{k} = {json.dumps(v)}" for k, v in constants.items()]
    bindings = ", ".join(f"{key} = var.{field}" for key, field in fields.items())
    settings.append(f"probe_values = {{{bindings}}}")
    (module / "probe.tf").write_text(
        "locals {\n" + "\n".join(settings) + "\n}\n" + _PROBE
    )
    return _run_probe(module, root, variables, fields)


def _run_probe(
    module: Path, root: Path, variables: dict[str, object], fields: dict[str, str]
) -> bool:
    """Accept only the complete expected boolean vector and empty diagnostics."""
    # Preserve the selected binary while discarding caller variables and tracing.
    executable = Path(str(local.which("tofu"))).absolute()
    command = local["env"][
        "-i", "PATH=/usr/bin:/bin", f"HOME={root}", f"TMPDIR={root}", str(executable)
    ]
    with local.cwd(str(module)):
        status, _, _ = command["init", "-backend=false", "-input=false"].run(
            retcode=None
        )
        if status:
            return False
        for field in fields.values():
            variables[field] = secrets.token_hex(24)
        with (module / "control.auto.tfvars.json").open("x") as stream:
            os.fchmod(stream.fileno(), 0o600)
            json.dump(variables, stream)
        variables.clear()
        console = (
            command["console", "-no-color"]
            << "nonsensitive(jsonencode(local.probe_result))\n"
        )
        status, stdout, stderr = console.run(retcode=None)
    expected = [True, True, False, True] + [False] * (2 * len(fields))
    return (
        status == 0
        and not stderr
        and stdout.strip() == json.dumps(json.dumps(expected, separators=(",", ":")))
    )


@pytest.mark.parametrize("name", ["cnpg", "valkey"])
def test_credential_isolation(name: str, tmp_path: Path) -> None:
    """Only intended Secret leaves may contain generated credential payloads."""
    with tempfile.TemporaryDirectory(dir=tmp_path) as directory:
        root = Path(directory)
        passed = _credential_probe(name, root)
    assert not root.exists(), "Private probe workspace survived teardown"
    assert passed, "Credential render or isolation control failed"


def test_selected_executable(tmp_path: Path) -> None:
    """Both isolated commands must reach the selected out-of-tree executable."""
    with tempfile.TemporaryDirectory(dir=tmp_path) as directory:
        root = Path(directory)
        tools = root / "selected tools"
        tools.mkdir()
        (root / "real-tofu").symlink_to(str(local.which("tofu")))
        wrapper = tools / "tofu"
        wrapper.write_text(
            "#!/bin/sh\n"
            'test "$PATH" = /usr/bin:/bin || exit 21\n'
            'test "$HOME" = "$TMPDIR" || exit 22\n'
            'test -z "${TF_LOG+x}${TF_VAR_probe+x}${TF_CLI_ARGS+x}" || exit 23\n'
            'echo "$1" >> "$HOME/commands"\n'
            'exec "$HOME/real-tofu" "$@"\n'
        )
        wrapper.chmod(0o700)
        with local.env(
            PATH=f"{tools}{os.pathsep}{local.env['PATH']}",
            TF_LOG="OFF",
            TF_VAR_probe="unwanted",
            TF_CLI_ARGS="-invalid",
        ):
            assert Path(str(local.which("tofu"))) == wrapper
            passed = _credential_probe("valkey", root)
        receipt = root / "commands"
        assert receipt.exists(), "Selected executable was bypassed"
        assert receipt.read_text().splitlines() == ["init", "console"]
    assert not root.exists(), "Private probe workspace survived teardown"
    assert passed, "Selected OpenTofu failed the credential controls"
