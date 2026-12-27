# 3.1.1. Define and validate the shared database fixture specification

Status: APPROVED. This task gives Nile Valley one typed source for the estate's
shared CNPG and Hyperspike Valkey fixture resources. Success is observable when
deterministic JSON is validated in Nile Valley CI and Nile Valley's existing
render paths derive the corresponding Kubernetes resources from that same local
artefact.

## Scope and governing decisions

Khufu roadmap task 3.1.1 assigns Nile Valley ownership of the shared fixture
specifications and production operator pins. Accepted Khufu ADR 0004,
[Shared fixture specifications](https://github.com/leynos/khufu/blob/main/docs/adrs/adr-0004-shared-fixture-specifications.md),
requires a digest-addressed, language-neutral JSON artefact, reproducible
canonicalization, and validation in Nile Valley CI before rendering. Khufu
vendors a pinned revision and records its digest in `platform.lock.toml`; its
ordinary validation never discovers or fetches a specification from the
network. Nile Valley's production rendering reads the specification from its
own tree and has no dependency on Khufu.

The upstream resource sources are `infra/modules/cnpg/manifests.tf` for
`postgresql.cnpg.io/v1`, kind `Cluster`, and
`infra/modules/valkey/manifests.tf` for `hyperspike.io/v1`, kind `Valkey`.
Verify both production operator pins from their authoritative module version
constraints, lock data, and documented source. Record the exact source and
resolved versions; a module default alone is insufficient if it can float.
Derive exact fields, defaults, required values, units, and rendered behaviour
from both `manifests.tf` sources and their tests. Trace every artefact field to
a source and rendered destination. Remove duplicate literal resource values
from render paths once they read this artefact. Do not copy all OpenTofu
variables or invent a parallel application contract. Keep secrets as references
or redacted markers; never include credential values.

This task creates and validates the local artefact and integrates Nile Valley's
own render paths with it. The selected format is one canonical JSON bundle with
a JSON Schema sidecar. The merged Git revision and verified bundle/schema
digests identify the source artefact. That source publication is distinct from
estate baseline promotion and any registry release. This task does not promote
a baseline, update Khufu's platform lock, publish to a registry, or make
release decisions. Record any such later action as a separate owner-authorized
operation.

## Artefact paths and canonical bytes

The source artefact is `fixtures/platform/shared-fixtures.json`; the schema
sidecar is `fixtures/platform/shared-fixtures.schema.json`. The bundle uses
`$schema` `https://json-schema.org/draft/2020-12/schema`, `$id`
`urn:nile-valley:fixture-specifications:1.0.0`, and `schema_version: "1.0.0"`.

Proposed canonical bytes are UTF-8 without a byte-order mark, object keys
sorted by Unicode code point, compact JSON separators `,` and `:`, literal
UTF-8 characters rather than escaped non-ASCII, and no trailing newline. The
schema rejects non-finite numbers and floating-point values; fractional
quantities, if required by actual source fields, use schema-defined strings.
SHA-256 covers these exact bundle and schema bytes separately. Record both
digests with the exact merged Git revision. A registry digest or estate
promotion is not implied by those Git source receipts.

## Data contract and invariants

- The bundle identifies its schema version and contains typed CNPG Cluster
  and Hyperspike Valkey fixture specifications.
- Resource identity is explicit and stable: API version, kind, namespace/name
  policy, and the fields used to render the resource are typed and validated.
  The exact field set is derived from the current `manifests.tf` sources in M1.
- Production operator version pins remain owned by Nile Valley. Where the
  specification carries a qualified operator version, the value must be sourced
  from the existing Nile Valley pin and checked for consistency. Both CNPG and
  Hyperspike pins are verified against authoritative source constraints/lock
  data and their documented versions. This task does not change either pin.
- No plaintext credentials, private keys, tokens, or secret payloads are
  present. Existing secret references remain references.
- Canonicalization is deterministic across runs and independent of map
  iteration order. The digest covers the exact canonical artefact bytes.
- Before switching render paths, capture semantic production render baselines
  from the existing modules for both CNPG and Valkey. After switching, compare
  normalized Kubernetes objects and prove the same production semantics, apart
  from the source of their values. Delete duplicate literals only after the
  artefact-backed output matches the recorded baseline.
- Nile Valley renders from the checked-in artefact. OpenTofu's `file()` is
  not treated as JSON Schema validation; CI performs schema validation before
  any render or plan that consumes the artefact.
- CNPG and Valkey outputs retain the production semantics already expressed
  by their modules. The artefact does not silently change replicas, storage,
  networking, backup, topology, or credential behaviour.

The model is a versioned typed value containing the two resource
specifications, their source operator pins, and canonical JSON bytes. The
representation relation maps each typed value to the exact rendered resource
fields in its existing module. Correctness follows by checking schema validity,
deterministic canonical serialization, and semantic equality of rendered
resource identities and fields. Unit and integration tests compare the typed
source projection to actual rendered Kubernetes objects. This is a finite
serialization and mapping obligation; formal verification is not warranted.

## Acceptance criteria

- A versioned JSON Schema describes the bundle, rejects unknown or malformed
  fields, and reports a stable JSON pointer for invalid input.
- The canonical JSON artefact validates against that schema and has a
  deterministic SHA-256 digest. Repeated generation from unchanged source
  values yields byte-identical output and digest.
- CNPG `Cluster` and Hyperspike `Valkey` GVKs exactly match the upstream
  `manifests.tf` sources. Required resource identity and rendered fields are
  compared semantically against outputs from the existing module renderers.
- Tests fail if the schema accepts a missing required identity, wrong GVK,
  wrong field type, unknown field, stale operator pin, or credential value.
  Secret canary strings are absent from artefact bytes, schema errors, and
  rendered evidence.
- Nile Valley CI validates the artefact before its OpenTofu rendering checks.
  A deliberately malformed artefact makes the fixture validation check fail
  before a renderer consumes it.
- Existing module outputs and consumer behaviour remain unchanged for the
  current production baseline. Tests cover both CNPG and Valkey, not only their
  shared wrapper.
- No publication, baseline promotion, Khufu lock update, or release operation
  is performed or claimed by this task.

## Non-goals

This task does not move platform lock ownership into Nile Valley, create a
Khufu application contract, change the estate's operator pins, publish an
artefact, promote a new baseline, update Khufu, or add online discovery. It
does not replace module-specific policy or acceptance tests with artefact
schema checks.

## Milestones

### M1. Derive fields from the actual source and rendering behaviour

Use CodeGraph to inspect the CNPG and Valkey manifest generation symbols and
their tests. Build a field traceability table from the current `manifests.tf`
outputs to the typed JSON model and rendered Kubernetes objects. Record which
values are production operator pins and which are fixture settings. Confirm
that secrets remain references. Resolve only fields already represented by the
modules. Record any ambiguous ownership or field semantics as an open question
rather than inventing a value.

Acceptance: every schema field has a source line/symbol, type, rendered
destination, and existing test or a planned assertion. Both operator pins have
authoritative-source evidence and an explicit verification result.

### M2. Add schema, canonicalization, and negative-control tests

Add a JSON Schema and tests for valid CNPG/Valkey specifications, malformed
versions, missing fields, wrong GVKs, bad types, unknown fields, pin drift, and
secret canaries. Test canonical byte generation and stable SHA-256 over
multiple insertion orders. Ensure schema validation fails before rendering.

Acceptance: negative controls fail for the intended schema or digest reason; no
malformed case reaches the renderer.

### M3. Add the local fixture artefact and connect existing render paths

First capture and review the current production render baselines for both
modules. Create the versioned canonical JSON bundle in Nile Valley's tree. Read
it from existing local render paths, remove duplicate literals, and preserve
the recorded production output semantics. Avoid adding Khufu as a dependency to
OpenTofu or scripts.

Acceptance: generated/rendered CNPG and Valkey resources match their current
module contract and are derived from the same validated local specification.
Normalized artefact-backed output matches the pre-change production baselines
for both modules.

### M4. Gate validation in Nile Valley CI

Add a CI check that validates the checked-in artefact against its schema and
checks canonical digest reproducibility before any dependent fixture render or
OpenTofu validation. Make the check fail closed on missing schema, artefact,
unsupported version, or mismatch.

Acceptance: valid artefact passes and a malformed artefact fails the named CI
check before rendering.

### M5. Document handoff and limitations

Document local ownership, schema versioning, canonical digest rules, and the
consumer relationship in the appropriate Nile Valley documentation and contents
index. State that publication and baseline promotion are separate
owner-authorized operations.

Acceptance: another repository can consume the local artefact contract without
relying on OpenTofu to perform schema validation.

## Exact validation commands

Run from the Nile Valley repository root. Capture output and exit status for
each command. Use the actual target names in the checked-in Makefile.

```sh
make fmt
make check-fmt
make lint
make test
make cnpg-test
make valkey-test
make platform-render-test
```

If one named target is an aggregate, record its actual scope and run the
specific schema and render test commands separately. Do not report a required
validation as passed if its target does not exist or cannot execute.

## Failure handling and rollback

If a field cannot be traced to existing module behaviour, leave it out of the
model until its owner resolves the semantics. Do not guess production defaults.
If canonicalization or digest reproducibility fails, retain the previous
artefact and investigate byte-level differences before changing the format. If
schema validation fails, do not allow render steps to proceed.

If the new model changes current CNPG or Valkey rendering, stop and identify
the precise behavioural change. Do not compensate by changing operator pins,
production replica counts, storage, backup, or credentials in this task.
Rollback restores the prior local render input and removes only new generated
artefacts owned by this change. Do not publish, promote, or modify any remote
baseline while rolling back.

## Completion record

Record exact source revision, schema and artefact versions, canonicalization
algorithm, artefact and schema SHA-256 digests, exact merged Git revision,
authoritative source and resolved values for both operator pins, field
traceability, pre/post render baseline evidence, test commands and results, and
CI check name. State separately whether estate promotion or registry release
has occurred, and do not imply either from the merged source revision. Do not
record credentials or unbounded logs.
