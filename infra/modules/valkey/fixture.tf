locals {
  # Only invariant fields come from the shared baseline. Keep per-deployment
  # inputs authoritative for names, topology, storage and credentials.
  fixture = jsondecode(file("${path.module}/../../../fixtures/platform/shared-fixtures.json")).valkey.resource
}
