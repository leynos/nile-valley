#!/usr/bin/env -S uv run python
# /// script
# requires-python = ">=3.13"
# dependencies = ["jsonschema==4.26.0", "python-hcl2==7.3.1"]
# ///
"""Verify the offline platform fixtures before starting an OpenTofu renderer.

Use jsonschema for full Draft 2020-12 validation. The reviewed sidecar digest
is checked before interpreting any schema keywords, including references.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import hcl2
from jsonschema import Draft202012Validator
from lark.exceptions import LarkError

PLATFORM = Path(__file__).resolve().parents[1] / "fixtures" / "platform"
_SCHEMA = "shared-fixtures.schema.json"
_BUNDLE = "shared-fixtures.json"
_SCHEMA_SHA256 = "b4961b6de12eae9bfab1c052c3e542be3e544d5c81f16999e51e5f06650cb79d"


# These module inputs can be overridden. Compare their declared defaults with
# the published baseline rather than changing nullable or validation semantics.
_COMMON = {
    "chart_repository": "operator/repository",
    "chart_name": "operator/chart",
    "chart_version": "operator/version",
    "cluster_name": "resource/metadata/name",
    "resource_requests": "resource/spec/resources/requests",
    "resource_limits": "resource/spec/resources/limits",
}
_FIELDS = {
    "cnpg": {
        **_COMMON,
        "cluster_namespace": "resource/metadata/namespace",
        "instances": "resource/spec/instances",
        "image_name": "resource/spec/imageName",
        "primary_update_strategy": "resource/spec/primaryUpdateStrategy",
        "primary_update_method": "resource/spec/primaryUpdateMethod",
        "storage_class": "resource/spec/storage/storageClass",
        "storage_size": "resource/spec/storage/size",
        "database_name": "resource/spec/bootstrap/initdb/database",
        "database_owner": "resource/spec/bootstrap/initdb/owner",
    },
    "valkey": {
        **_COMMON,
        "namespace": "resource/metadata/namespace",
        "nodes": "resource/spec/nodes",
        "replicas": "resource/spec/replicas",
        "anonymous_auth": "resource/spec/anonymousAuth",
        "cluster_domain": "resource/spec/clusterDomain",
        "prometheus_enabled": "resource/spec/prometheus",
        "service_monitor_enabled": "resource/spec/serviceMonitor",
        "tls_enabled": "resource/spec/tls",
        "storage_class": "resource/spec/storage/storageClassName",
        "storage_size": "resource/spec/storage/resources/requests/storage",
        "password_secret_name": "resource/spec/servicePassword/name",
        "password_secret_key": "resource/spec/servicePassword/key",
    },
}


def _declared_defaults(module: Path) -> dict[str, object]:
    """Read HCL literals, e.g. chart_version, without evaluating expressions."""
    defaults = {}
    for path in sorted(module.glob("variables-*.tf")):
        with path.open(encoding="utf-8") as source:
            for block in hcl2.load(source)["variable"]:
                defaults.update(block)
    return {name: variable.get("default") for name, variable in defaults.items()}


def _default_error(modules: Path, document: dict) -> str | None:
    """Locate a declared default that drifted, e.g. /cnpg/operator/version."""
    for module, fields in _FIELDS.items():
        defaults = _declared_defaults(modules / module)
        for name, path in fields.items():
            value = document[module]
            for key in path.split("/"):
                value = value[key]
            if canonical(defaults[name]) != canonical(value):
                return f"/{module}/{path}"
    return None


def canonical(value: object) -> bytes:
    """Encode the shared JSON profile, e.g. canonical([1, 2]) returns b'[1,2]'."""
    return json.dumps(
        value,
        allow_nan=False,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode()


def _load(raw: bytes) -> dict[str, object]:
    """Require one canonical object, rejecting values such as b'{"a":1.0}'."""

    def invalid_number(_: str) -> None:
        """Reject floating-point tokens, including NaN and infinity."""
        raise ValueError("Invalid number")

    value = json.loads(
        raw.decode(), parse_float=invalid_number, parse_constant=invalid_number
    )
    # Duplicate keys and non-canonical escaping cannot survive a round trip.
    if not isinstance(value, dict) or canonical(value) != raw:
        raise ValueError("Invalid encoding")
    return value


def _validate(schema: bytes, bundle: bytes) -> str | None:
    """Return a known pointer such as /cnpg/resource/kind on a contract error."""
    if hashlib.sha256(schema).hexdigest() != _SCHEMA_SHA256:
        raise ValueError("Unrecognized schema")
    contract = _load(schema)
    Draft202012Validator.check_schema(contract)
    validator = Draft202012Validator(contract)
    error = next(validator.iter_errors(_load(bundle)), None)
    if error is None:
        return None
    # The closed schema descends only through named properties. Do not print
    # the offending value, unexpected property name or raw exception.
    return "".join(f"/{key}" for key in error.absolute_path)


def main(
    directory: Path = PLATFORM,
    modules: Path = PLATFORM.parents[1] / "infra" / "modules",
) -> int:
    """Print verified SHA-256 receipts, e.g. main() returns zero on success."""
    try:
        schema = (directory / _SCHEMA).read_bytes()
        bundle = (directory / _BUNDLE).read_bytes()
        pointer = _validate(schema, bundle)
        if pointer is None:
            pointer = _default_error(modules, _load(bundle))
    except (OSError, ValueError, RecursionError, KeyError, LarkError):
        print("Invalid fixture source or schema", file=sys.stderr)
        return 1
    if pointer is not None:
        print(f"Invalid fixture at {pointer or '<root>'}", file=sys.stderr)
        return 1
    for name, raw in ((_BUNDLE, bundle), (_SCHEMA, schema)):
        print(f"{hashlib.sha256(raw).hexdigest()}  {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
