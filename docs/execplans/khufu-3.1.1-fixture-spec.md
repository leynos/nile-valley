# 3.1.1. Define and validate the shared database fixture specification

Status: IN PROGRESS. This task gives Nile Valley one typed source for the
estate's shared CNPG and Hyperspike Valkey fixture resources. Success is
observable when deterministic JSON is validated in Nile Valley CI and Nile
Valley's existing render paths derive the corresponding Kubernetes resources
from that same local artefact.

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

## M1 and M2 evidence

The source revision was `305032db6c0380304f8503aef02ea41eb66f5a08`. OpenTofu
1.13.2 evaluated the unchanged modules in a private archive, in default render
mode. No cluster, plan or apply was involved. The following command was run
inside each module with `key=cluster_manifest` for CNPG and
`key=valkey_cluster_manifest` for Valkey.

```sh
tofu init -backend=false -input=false -no-color
chart=local.flux_helmrelease_manifest.spec.chart.spec
repo=local.flux_helm_repository_manifest.spec.url
echo "jsonencode({resource=local.$key,chart=$chart,repository=$repo})" | tofu console -no-color
```

The CNPG provider lock lists Kubernetes 2.25.2 and Helm 2.13.2, incompatible
with `versions.tf`. The first init exited 1. Running init with `-upgrade` only
in that private copy resolved Kubernetes 2.38.0 and Helm 3.1.2. Valkey had no
provider lock and resolved Kubernetes 3.0.1 and Helm 3.1.2. Provider locks do
not pin charts. Both `variables-core.tf` files at lines 63–104 require exact
semantic versions. The defaults, the module README inputs, and the rendered
HelmRelease agree on `cloudnative-pg` 0.26.1 and `valkey-operator` 0.0.60.
These are chart versions. The aggregate `platform_render/main.tf` excludes
Valkey due to provider incompatibility, so its own module supplied the Valkey
evidence.

After decoding the console string, canonical JSON SHA-256 receipts including
the Flux source reference and Kubernetes labels were as follows.

- CNPG `88298e4c6d5a502aaafb4d8ae4c4333ca838a28538c5ce07b84d7e914d9f93d5`.
- Valkey `55b0039e66ed4808d3e975eec5bc1819ad9461beeaa431342f8eb7192f34fc82`.

For both modules, omit Flux source references and management labels from the
shared projection. The module supplies both at render time. The schema fixes
each typed leaf to the reviewed baseline. Optional branches and caller
overrides remain module inputs. The following trace uses paths relative to
`infra/modules/{cnpg,valkey}`. Compare every listed field in the default render
against the corresponding JSON projection in M3.

| JSON field                                                                    | Existing source                                                    | Type and rendered destination                                   |
| ----------------------------------------------------------------------------- | ------------------------------------------------------------------ | --------------------------------------------------------------- |
| `$schema`, `$id`, `schema_version`                                            | This plan, canonical bytes                                         | Contract strings only                                           |
| `operator.repository`, `chart`, `version`                                     | `variables-core.tf` and `locals.tf` chart settings                 | Strings to HelmRepository URL and HelmRelease chart and version |
| `resource.apiVersion`, `kind`                                                 | `manifests.tf` cluster declarations                                | GVK strings on Cluster and Valkey                               |
| `resource.metadata.name`, `namespace`                                         | `variables-cluster.tf` cluster name, `variables-core.tf` namespace | Strings to metadata, subject to caller override                 |
| `spec.resources` requests and limits                                          | Both `variables-cluster.tf` resource objects                       | CPU and memory quantity strings at the same paths               |
| CNPG `instances`, `imageName`, `primaryUpdateStrategy`, `primaryUpdateMethod` | `variables-cluster.tf` lines 17–39 and 102–125                     | Instance count integer and three strings to Cluster spec        |
| CNPG `storage`                                                                | `variables-cluster.tf` lines 40–64                                 | Size quantity and storage class strings                         |
| CNPG `bootstrap.initdb`                                                       | `variables-cluster.tf` lines 65–101 and `locals.tf` PostGIS SQL    | Database and owner strings, ordered SQL string list             |
| CNPG `enableSuperuserAccess`                                                  | `manifests.tf` cluster spec                                        | Boolean to Cluster spec                                         |
| Valkey `nodes`, `replicas`, `clusterDomain`                                   | `variables-cluster.tf` lines 17–51                                 | Two integer counts and DNS suffix string                        |
| Valkey `storage`                                                              | `variables-cluster.tf` lines 52–83                                 | Requested storage quantity and class name strings               |
| Valkey `anonymousAuth`, `servicePassword`                                     | `variables-credentials.tf` lines 1–34                              | Boolean and Secret name and key strings only                    |
| Valkey `prometheus`, `serviceMonitor`                                         | `variables-cluster.tf` lines 154–167                               | Monitoring flags in Valkey spec                                 |
| Valkey `volumePermissions`, `tls`                                             | `manifests.tf` lines 93–94, `variables-tls.tf`                     | Booleans in Valkey spec                                         |

The validator uses jsonschema 4.26.0 for Draft 2020-12. Verify the reviewed
schema digest before evaluating any references. Both documents must round trip
byte for byte. The focused run used Python 3.13.13 and the following commands.

```sh
uv run --python 3.13 --with pytest --with jsonschema==4.26.0 --with hypothesis \
  python -m pytest -q scripts/tests/test_shared_fixtures.py
uv run --offline --python 3.13 scripts/validate_shared_fixtures.py
```

All 32 cases passed. The validator exited zero and emitted these SHA-256
receipts for the unmerged working tree.

- Bundle `9f9838fcb5d4e722a463179e6e587ce7b3919065985eb509574163176341d25b`.
- Schema `b4961b6de12eae9bfab1c052c3e542be3e544d5c81f16999e51e5f06650cb79d`.

No publication or estate promotion has taken place.

## M3 through M5 evidence

The modules now read the exact bundle relative to `path.module`. They take the
API version, kind, fixed flags and PostGIS bootstrap statements from the shared
projection. OpenTofu variable defaults require literal values. Keep the
existing public validation and override behaviour, compare the declared
defaults with the bundle using python-hcl2 7.3.1 and compare complete default
objects separately. Terratest stages the bytes under a private repository
layout, including sibling modules for the aggregate renderer.

The default console receipts matched M1 byte for byte after the switch. The
following non-default console cases also matched their pre-change receipts.
Pass each assignment using `-var=key=value` to the M1 console command. Both
cases used `cluster_name=fixture-override`, `chart_version=1.2.3` and
`storage_size=9Gi`.

- CNPG with `postgis_enabled=false`, `instances=1` and `database_name=example`
  produced `673b6f1120a62fc94924bd20008945cfa2c7e064bb1fa6f8026e4339b032ea01`.
- Valkey with `anonymous_auth=true`, `persistence_enabled=false`, `replicas=2`,
  `tls_enabled=true` and `cert_issuer_name=issuer` produced
  `55ff277f0b770ca8a0c3351636715b1dcee3457c67b8194de32a871edd8b7948`.

The named CI step **Validate shared platform fixtures** and the local render
targets run `make validate-shared-fixtures`. The updated focused pytest command
adds `--with python-hcl2==7.3.1` to the M2 invocation. All 34 cases passed,
including changing each module chart pin independently. In a private copy,
adding a generated unknown password field to Valkey caused the validator to
exit 1 and Make to exit 2 at `/valkey/resource/spec` without executing the
dependent test or echoing the field value.

Both cases of `make shared-fixture-render-test` passed. The first prototype
tried to decode the sensitive manifests map and received only the OpenTofu
sensitivity marker. The final comparison runs entirely inside the console and
returns a Boolean. Each test checks the actual decoded resource YAML and chart
inputs, then changes only the private kind to prove the renderer reads the
bundle. These fresh HCL copies resolve providers without a backend. The
[developers' guide](../developers-guide.md#shared-database-fixtures) documents
the operator check and digest handoff.

The original CNPG example lock blocked `TestCNPGModuleRenderOutputs` during
provider resolution. A disposable archive of staged tree
`e81260a3dcd6bbc79b5934bd199d401eb4cf04bf` plus the exact diff from
`76358ed078161596d0ebfe58166b5e3a484d1331` to PR 185 head
`30cff27b5299b9b8bb9da0ce91684f9e46e7785b` passed both
`TestCNPGModuleRenderOutputs` and `TestValkeyModuleRenderOutputs`. Run
`go test -p 1 -count=1 -timeout 8m -run "^$name$" .` inside the respective
module test directories. These are isolated render examples. No production
state, provider lock or shared worktree ancestry was changed. Full gates,
hosted CI and the merged revision remain pending.

A second private copy of staged tree `a840e98d8ca65b0bf0c68c2eb779c769803f08f4`
plus the same PR 185 diff passed both named render tests and
`TestPlatformRenderModuleValidate` after copying the aggregate module with its
siblings. The additional `TestPlatformRenderModuleRendersManifests` failed
because the full example hardcodes six feature flags supplied by the test.
Exposing those inputs in scratch uncovered missing CNPG Vault path references.
Supplying test-only references then exposed two sensitive output errors. These
aggregate harness repairs remain a separate prerequisite. The direct module
comparisons passed independently and do not establish aggregate acceptance.

## Integration with the render harness

On 27 December 2026 the fixture branch retained the planning revision
`305032db6c0380304f8503aef02ea41eb66f5a08` and integrated the published harness
revision `0cc2ee22f038c6823ed50f7a406d2305b8293c20`. Its example already
forwards the flags and keeps sensitive output protected. The aggregate render
test first failed with the old workspace copy. Switching the new
`render_workspace_test.go` setup to the private fixture helper preserved the
module siblings and the exact local bundle together.

On combined tree `883aa2ac9f38e2c21c3c5376f67cf6ee53fa7c66`, the 34 focused
Python cases and both `make shared-fixture-render-test` comparisons passed. The
following focused commands also passed. All five named tests ran, including the
aggregate render that was previously blocked.

```sh
set -o pipefail
render_case() {
  go test -p 1 -parallel 1 -json -count=1 -timeout 8m -run "$1" . |
    jq -Rr 'fromjson? | select(.Action=="pass" or .Action=="skip" or .Action=="fail") | [.Action,.Test] | @tsv'
}
cd infra/modules/platform_render/tests
render_case '^TestPlatformRenderModule(RendersManifests|VaultOptionalWhenEsoDisabled|OutputPolicy)$'
cd ../../cnpg/tests
render_case '^TestCNPGModuleRenderOutputs$'
cd ../../valkey/tests
render_case '^TestValkeyModuleRenderOutputs$'
```

Filter each JSON event stream to test names and final statuses before logging
it. Never retain raw OpenTofu output. Both source digests remain unchanged.
Full candidate gates and hosted acceptance remain pending.

## PR 213 review and qualification limits

Assessment 8174256763 reviewed `f680f88be3ac049dab8512108ce34df84a846fe2` on
`0cc2ee22f038c6823ed50f7a406d2305b8293c20`. The two module defaults and
explicit renders above establish candidate chart versions only. CodeGraph's
chart version references include both modules' variable and resource
declarations. Neither declaration establishes the active values of the
deployment inputs. The aggregate excludes Valkey. No authoritative production
deployment record for either chart has been verified. Compare the exact chart
names and versions with the approved deployment inputs or operator-provided
release receipts before qualifying either production pin. Do not infer a
production mismatch, promote the bundle or record a merged revision from this
draft.

The retained local logs for the reviewed increment give the following results.
They predate the workspace repair.

- `make fmt` and `make check-fmt` completed after correcting one formatting
  difference. The final formatting check reported 56 unchanged files.
- `make lint` completed. The first Markdown check rejected spelling. The
  corrected Markdown, spelling and diagram checks completed successfully.
- `make test` reported 733 passes and three skips in
  `scripts/tests/test_codescene_rules.py`. A focused rerun with `pytest -q -rs`
  passed 34 cases and confirmed all three skips at line 555 because
  `code-health-rules.json` was absent.
- `make validate-shared-fixtures` reported both recorded digests.
  `make shared-fixture-render-test` passed two comparisons.
- `make platform-render-test` passed all 11 top-level Go tests in 31.764 s.
- `make cnpg-test` and `make valkey-test` have no retained full-suite
  receipts. Each has a passing focused render test as recorded above. Keep both
  full suites unverified until their own receipts are available. The three
  Valkey apply cases require a disposable authorized cluster and kubeconfig.
  They are outside the non-deploying checks.

The focused workspace regression failed before repair. The example's relative
lookup reached `/fixtures/platform/shared-fixtures.json` outside the temporary
module. Using `SetupFixtureTerraform` in `setupApply` now stages the exact
example under `infra/modules/valkey/examples/basic` with its module and
byte-identical bundle. The command below passed without initializing a
provider, using a kubeconfig or applying resources.

```sh
cd infra/modules/valkey/tests
go test -p 1 -v -count=1 -run '^TestValkeyFixtureWorkspace$' .
```

For the non-deploying suite run `make cnpg-test` and
`GOFLAGS='-p=1 -skip=^TestValkeyModuleApply' make valkey-test` from the
repository root. Preserve the excluded apply tests as outstanding evidence.

## Updated render harness integration

On 29 December 2026, integrating PR 212 at
`a054ae6f98bc714b5d6e0e94691c89840c371e46` preserved the fixture-aware
workspace and the outer cleanup assertion. Register the assertion before calling
`SetupFixtureTerraform` so Go removes the temporary directory first. The
combined tree `9a61ae4943197071a539ca77e164cb35d067ec85` passed the Valkey
workspace command above and four platform render tests. From
`infra/modules/platform_render/tests`, repeat with the earlier helper.

```sh
render_case '^Test(PlatformRenderModuleRendersManifests|SensitiveReferenceFailure|StrayDisabledPath|WrapperFeatureDefaults)$'
```

All five cases ran without skips. No apply or deployment was attempted.

## Verification after the workspace repair

The earlier missing receipts are superseded for the non-deploying cases. At
staged tree `b8f174c9`, `make cnpg-test` passed 28 cases including subtests in
4.288 seconds. The filtered Valkey command above passed 28 cases including
subtests in 5.712 seconds. Neither run reported a skipped case. The filter
excluded the Valkey apply cases before selection. They remain unverified.

Integrating the cleanup observer from `bdbce2d` produced `cf87b66`. The
workspace owner now removes the enclosing repository tree before the observer
checks absence. All eight local gates passed with Python 3.12. These were
formatting, format checking, lint, test, platform rendering, Markdown lint,
Nixie and spelling. The Python suite passed 733 tests with three optional
CodeScene skips. Platform rendering passed 24 cases including subtests in
87.752 seconds. The earlier Python 3.14 lint attempt failed to build
`rustworkx`. The hosted Python 3.14.7 test run separately reported 699 passes
and 37 skips. Hosted CI did not repeat the local shared fixture comparison. No
production chart pins or merged bundle have been verified.

This revision incorporates PR 212's documentation update at `8d10643`.
Assessment 8175729086 confirmed the Valkey workspace repair. The remaining
qualification needs authoritative deployment inputs for both charts.

## Production rendering guard and private reference controls

Assessment 8175993350 identified a path that could run OpenTofu before
validating the shared fixture. The invalid-bundle case initially called both
stubbed commands and failed its refusal assertion. The renderer now validates
the bundle, schema and module defaults from its own module root before creating
the variables directory. Its script metadata pins the same two validator
dependencies as the existing fixture command. The valid case still runs
initialization and rendering. The invalid case requires zero calls and no
staging directory.

The interoperability guide now anchors the existing relative paths at `infra/`.
The real tests copy each module under `infra/modules/` alongside the
repository-relative fixture tree. Each supplies a generated private Vault
reference and requires OpenTofu to observe it. Only the shared database
resource is checked for raw and encoded leakage. Console diagnostics and
comparison output are checked separately. Deliberately copying that reference
into the fixture kind must fail even though both sides of the comparison read
the same modified source.

With the M2 dependencies plus Plumbum, Cyclopts and PyYAML, run from the root:

```sh
python -m pytest -q scripts/tests/test_render_platform_manifests.py \
  scripts/tests/test_shared_fixtures.py scripts/tests/shared_fixture_render.py
```

All 42 cases passed on Python 3.13, including both actual OpenTofu comparisons.
No deployment or authority for production pins follows from these checks.

### M3 credential controls on 29 December 2026

The lead accepts assessment 8176383949. A Vault reference does not exercise a
credential payload. Preserve the existing default comparisons. Add isolated
real OpenTofu console cases with ESO disabled. Enable CNPG backups with
different generated access and secret values. For Valkey use an inline
generated password with anonymous authentication disabled. Use private
disposable inputs, no live credentials and no apply.

Require the expected shared resource and exactly one intended Secret by
namespace, name and kind. Verify each expected key as raw string data or
once-encoded data. Exempt only the verified leaf from the leak check. Reject
raw or encoded copies in other keys, metadata, sibling manifests, diagnostics
or retained evidence. Verify presence and isolation separately on rendered
manifests. Return only booleans. Use private variables without interpolation.
Disable inherited tracing, variables and CLI overrides. Isolate state and
history. Never log the payload even on failure. Clean up on all paths.

The positive case must return true. Modify isolated copies to remove or
misdirect the expected value and to leak each representation into the shared
resource. Require false after a successful evaluation for each mutation. A
command failure proves nothing about detection. Run the focused command above,
then the M2 gates. Record counts and teardown. Keep production pins, cluster
apply, publication and promotion outside this test amendment. Revert the
controls together if they cannot protect generated input and retain the
qualification gap explicitly.

### M3 credential control receipt

The two new console cases used private disposable module trees, generated
payloads in mode 0600 input files and isolated homes. They started OpenTofu
with an empty inherited environment and explicit executable path. The probe
checked the rendered resource and Secret identities and required each key to
match in string data or once-encoded data. Counting both representations over
the complete manifest map required exactly one occurrence per payload.

The missing-leaf copy failed the presence predicate for each module. Four CNPG
and two Valkey copies leaked one raw or encoded payload apiece into the shared
resource. All six failed isolation. Both console processes exited successfully
with the exact expected boolean vectors and empty diagnostics. The tests
verified both private directories were absent after cleanup. No provider apply,
live credentials or cluster were involved.

The preceding focused command passed 44 cases in 14.83 seconds with CPython
3.13, including the two original comparisons. Scoped Ruff passed and CodeScene
rated the test module 10.00. The full repository gates remain separate.

### M3 executable selection repair

Assessment 8180784852 identified a difference between the default renderer and
the isolated credential probes. Before the repair, selecting an executable in a
private directory outside the system search path failed the new test with
`Selected executable was bypassed`. The probe now resolves OpenTofu to an
absolute path before changing directory or clearing the environment.

The selected wrapper recorded exactly `init` and `console`. It required the
restricted child search path, matching private home and temporary directories,
and absence of inherited tracing, input and CLI variables. It then delegated to
the real OpenTofu binary. The existing credential predicates passed, and the
private directory was absent after cleanup. The focused command above passed
all 45 cases in 20.78 seconds on Python 3.13. Scoped Ruff and CodeScene passed.
Full gates remain separate.

### M3 gate record for the executable selection repair

On 29 December 2026 the following gates passed in order on the candidate
published as `cb903740cd517d2dc7b0b388c5362574e51d9abd`. The logged tree
`00d40bee` differs from the committed tree `138b74b4` only in the formatting of
this plan.

```sh
export UV_PYTHON=3.12
make fmt
make check-fmt
make lint
make test
make platform-render-test
make markdownlint
make nixie
make spelling
```

Local pytest collected 737 cases. Of these, 734 passed and three skipped
because the optional CodeScene rules file was absent. The skipped checks cover
its schema, justifications and glob matches. The platform render gate validated
the shared fixtures and passed the Go suite. Markdown lint checked 56 files
with no errors. Diagram and spelling checks passed. Hosted build 52491519770
passed separately with 700 Python cases passing and 37 skipped. The 45 focused
OpenTofu cases above provide independent local evidence.

The three Valkey cluster apply cases remain unverified. Chart qualification
requires approved deployment inputs or release receipts. Record the merged
source revision and both fixture digests after landing. These checks do not
establish a published pin or estate adoption.
