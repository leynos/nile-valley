# 3.1.1 prerequisite. Exercise Nile Valley's aggregate render harness

Status: COMPLETE for EP-M1 through EP-M3 at `a054ae6`. Branch
`khufu-3.1.1-render-harness`. This is a living plan. Keep the progress,
evidence, decisions and recovery instructions current.

## Purpose / big picture

Nile Valley must demonstrate the behaviour of its existing aggregate renderer
before adopting shared database fixtures. The current test workspace loses
sibling modules. Restoring those modules reveals further defects in how the
test calls the full example. Success means a clean test run actually renders
the independent modules, checks their contribution and exercises the policy
without contacting a cluster or printing sensitive output.

## Constraints

Work on the test harness and its render-only example. Change no production
module, provider lock, deployment, chart version, application contract, policy
semantics or estate baseline. Do not introduce the shared fixture here.
Preserve the example's enabled set and the prohibition on aggregate Valkey.
Keep all sensitive values protected. Never remove sensitivity, dump manifests
to a terminal or log command arguments that can carry credentials. Use only
dummy inputs, local state and private temporary directories. Do not use a
cluster, live Vault service or cloud account.

## Tolerances (exception triggers)

Limit the repair to `infra/modules/platform_render/tests`, the full render
example under that module and directly relevant developer documentation. The
approved exception covers syntax only in
`infra/modules/platform_render/policy/outputs/manifest_counts.rego`. Reuse the
existing Terratest and testutil packages. Escalate a need for a production
change, a new dependency, a broader shared helper or a change to the policy
contract. Record the first unrelated failure separately and continue
independent checks. A failure to meet an obligation remains open.

## Risks

OpenTofu propagates sensitivity from maps into derived outputs. Identify the
exact affected root outputs and mark them sensitive where required. Logging raw
JSON, Terraform errors or Terratest argument lists can expose test data even
when the CLI masks the normal human-readable output. Disable command tracing
and use a quiet test logger before reproducing the failure. Report operation
names, exit status and sanitized diagnostics only.

A fixture test can pass because a wrong variable or a missing provider failed
first. Check successful initialization separately. Require the exact input
validation diagnostic from the expected module. Missing tools, unexecuted
assertions, skipped cases and policy loader failures are blockers.

## Progress

- [x] 2026-12-27 18:36 UTC. Confirmed the branch points to PR 185 and
  reconciled earlier scratch findings with the example and test sources.
- [x] 2026-12-27 18:41 UTC. EP-M1 reproduced the missing sibling failure
  and restored the example workspace.
- [x] 2026-12-27 18:47 UTC. EP-M2 exercised rendering, validation, counts
  and policy using private inputs and outputs.
- [x] 2026-12-29 04:33 UTC. EP-M3 reconciled the tested revision, local gates,
  skips and workspace cleanup for the first implementation.

## Surprises & discoveries

A disposable experiment combining PR 185 with the separate fixture candidate at
tree `a840e98d8ca65b0bf0c68c2eb779c769803f08f4` reached validation after
copying sibling modules. Rendering then failed for six undeclared flags.
Passing the flags through in scratch revealed two required CNPG Vault path
references. Supplying test-only references then uncovered two sensitive output
errors. These observations guide the reproduction. They do not establish a
passing result on this branch.

On the planning checkpoint `2801e62981456388a6531d1425d7f1ad4a46b67a`, the
focused positive render test failed at initialization with unreadable module
directories. With Open Policy Agent 0.64.1, the existing count policy would not
parse. Adding the version import alone revealed that `keys` was undefined. A
policy loader failure cannot prove a denial.

## Decision log

Keep the full example as the entry point. Its wrapper and the child module
serve distinct purposes. Tests exercise the real wrapper contract, including
the supplied feature switches. Reuse the repository's existing private-copy
mechanism with a relative source root. Coordinate with the next fixture PR so
it preserves the sibling modules while adding the fixture bytes.

The lead approved a syntax-only policy correction. Import Rego v1 and sum a
list of map values so equal contributions are counted separately. Preserve the
namespace, inequality and denial message. Use the existing locked YAML library
directly for the two ExternalSecret reference checks.

Keep Terratest's private copy and environment helpers. Invoke OpenTofu with a
quiet subprocess to prevent command and payload logging. Generated JSON inputs
use mode 0600 in the private example directory with mode 0700. Read the output
metadata before decoding values. Supply only the two count fields to conftest
and require its structured result.

## Outcomes & retrospective

Focused tests used Go 1.26.10, OpenTofu 1.13.2 and conftest with Open Policy
Agent 0.64.1. Run the following selections from
`infra/modules/platform_render/tests`. Each command must exit zero with no
skips. Retain only the names and statuses from the JSON event stream.

```sh
go test -p 1 -parallel 1 -json -count=1 -timeout 8m \
  -run '^(TestRejectMalformedModuleCounts|TestPlatformRenderModuleInputValidation)$' .
go test -p 1 -parallel 1 -json -count=1 -timeout 8m -run '^TestPlatformRenderModule(RendersManifests|OutputPolicy)$' .
```

All nine invalid input cases matched structured validation errors. The positive
render checked the actual CNPG references and found the generated canary in the
expected Secret and nowhere in diagnostics. The focused validation, ingress,
endpoint, path, disabled-module and null Vault cases passed. The count mutation
failed the equality check as intended. The policy accepted two contributions of
two with a total of four and rejected a total of two with the exact expected
denial. The real count projection also passed and changing its total by one
triggered the expected denial.

The [developer guide](../developers-guide.md#aggregate-render-tests) records
the private workspace and diagnostic rules. The first implementation at
`0cc2ee22f038c6823ed50f7a406d2305b8293c20` followed planning checkpoint
`2801e62981456388a6531d1425d7f1ad4a46b67a`. Its recorded local `make fmt`,
`make check-fmt`, `make lint`, `make test`, `make platform-render-test`,
`make markdownlint`, `make nixie` and `make spelling` each exited zero. The
script suite had 695 passes and three skips in `test_codescene_rules.py` for
the absent optional `.codescene/code-health-rules.json`. All eleven top-level
aggregate tests and nine validation subcases ran without skips. A separate
filesystem check confirmed all 18 copied module directories from that run were
absent. The hosted build and CodeScene passed on that head. Hosted script tests
do not exercise the aggregate harness. These receipts cover that exact
revision. The subsequent review evidence follows.

### Review qualification at a054ae6

The tested base was `30cff27b5299b9b8bb9da0ce91684f9e46e7785b`. Head
`a054ae6f98bc714b5d6e0e94691c89840c371e46` has tree
`d37e502d36475505ba7edffe470e1aa0b09bdff5`. The local logs named
`/tmp/*-nile-valley-khufu-3.1.1-d37e502d.out` recorded the following results.

- `make fmt`, `make check-fmt` and `make lint` exited zero.
- `make test` exited zero with 695 passes. All three skips were confined
  to the optional CodeScene configuration checks described above.
- `make platform-render-test` exited zero with 23 passing cases including
  subtests and no skips. All 19 distinct copied module roots listed in the log
  were independently checked for absence after the run.
- `make markdownlint`, `make nixie` and `make spelling` exited zero.

The
[hosted build](https://github.com/leynos/nile-valley/actions/runs/52451159432)
and
[CodeScene review](https://codescene.io/projects/76630/delta/results/9099811)
both passed on that exact head. The hosted build covers the scripts suite. The
aggregate evidence comes from the local run.

## Context and orientation

All paths in this section are relative to `infra/modules/platform_render`. The
aggregate module's `main.tf` loads Traefik, cert-manager, ExternalDNS, Vault
External Secrets Operator (ESO) and CloudNativePG (CNPG) via sibling paths. It
merges the GitOps manifest maps and checks for path collisions. The root for
the test invocation is `examples/full`. Its `main.tf` invokes the aggregate
module via `../..`. The Go suite in `tests/platform_render_test.go` currently
asks `infra/testutil/terraform.go` to copy just the aggregate directory. The
copy must instead preserve every relative module reference inside one private
test tree.

## Conformance basis

The base is
[Nile Valley PR 185](https://github.com/leynos/nile-valley/pull/185) at
`30cff27b5299b9b8bb9da0ce91684f9e46e7785b`, based on
`76358ed078161596d0ebfe58166b5e3a484d1331`. Khufu roadmap 3.1.1 and accepted
[ADR 0004](https://github.com/leynos/khufu/blob/main/docs/adrs/adr-0004-shared-fixture-specifications.md)
require evidence from Nile Valley's actual renderers. This prerequisite
restores the aggregate evidence path. It neither qualifies the separate Valkey
module nor completes fixture adoption.

## Verification plan

Model the enabled set as the supplied feature flags and each rendered
contribution as a map from relative path to YAML. Every enabled module must
contribute an expected path, and disabled modules must contribute none. The
cardinality of the merged map must equal both the reported total and the sum of
the per-module counts. Validate counts as non-negative integers and reject
missing, malformed or fractional values. Exercise a non-empty default case,
Traefik alone, disabled ESO and forbidden Valkey. Test each missing CNPG Vault
reference independently while both relevant switches are on.

Trust the actual installed OpenTofu, locked example dependencies and conftest
to render and evaluate policy. Verify their exit statuses and substantive
results. These are integration and finite data checks. Formal proof tooling
adds no meaningful coverage here.

## Plan of work and milestones

### EP-M1. Reproduce and isolate the full example

Begin with the focused render test below. Capture the reason for failure on the
actual base. Keep the existing directory structure by copying from `../..`
relative to the Go test package and selecting `platform_render/examples/full`
within it. Check sibling resolution and local cleanup. Do not use checkout
state or write generated files to the source tree. Verify that initialization
succeeds before investigating render errors.

### EP-M2. Restore render and policy checks

Declare and forward the six Boolean inputs the suite already supplies. Preserve
existing example defaults, with Valkey disabled. Supply synthetic distinct CNPG
superuser and application Vault paths for the enabled case. Verify each
rendered reference points at the matching path and key. Set each path to blank
independently and require its precise validation error. With ESO disabled,
explicitly supply null for the Vault address, certificate authority bundle and
both AppRole fields so example defaults cannot hide a dependency. Preserve root
sensitivity on the merged map and any derived sensitive outputs. Never apply
`nonsensitive` to silence an error.

Read required outputs privately and compare typed values with explicit
assertions. Check sensitivity metadata in the private JSON response before
examining values. Fail if the manifest map loses protection. Check actual
manifest keys, CNPG endpoint, ingress class and the enabled module set. Avoid
unchecked Go type assertions on JSON numbers. Ensure the output policy test
executes conftest against the existing namespace and rules. Restrict its
transient input file to mode 0600 and remove it on failure as well as success.
Verify that a generated canary cannot appear in captured diagnostics. Mutate a
private count or module contribution and require the matching assertion to
fail. Restore the input and rerun the same checks.

### EP-M3. Close the evidence trail

Document the example inputs, private copy layout, controls, exact tools, target
results and cleanup. Verify that the stack still targets the current
predecessor. Keep the fixture integration separate.

## Concrete steps

From the repository root, confirm the base and tools before running tests.
First ensure diagnostics are sanitized as described above. Keep bounded logs
with pipeline failure propagation. Use one test worker when diagnosing.

```sh
git branch --show-current
git rev-parse HEAD
command -v tofu
command -v conftest
tofu version
conftest --version
cd infra/modules/platform_render/tests
go test -p 1 -parallel 1 -count=1 -timeout 8m -run '^TestPlatformRenderModuleRendersManifests$' .
go test -p 1 -parallel 1 -count=1 -timeout 8m -run '^TestPlatformRenderModuleInputValidation$' .
cd ../../../..
```

For the complete candidate, have the repository gate runner execute the
following sequentially and inspect the results, including every skipped case in
the aggregate suite.

```sh
make fmt
make check-fmt
make lint
make test
make platform-render-test
make markdownlint
make nixie
make spelling
```

## Validation and acceptance

Require positive evidence from every existing aggregate test, the targeted
negative cases and the real policy check. A successful validate alone is
insufficient. Compare changed files with the approved scope and verify that the
private test workspace and policy files are gone. Record the commands, exit
statuses, tested base and head, and outstanding blockers without raw manifests,
credentials or sensitive state.

## Idempotence and recovery

Reruns use fresh private workspace copies. After interruption check ownership
before removing only this run's temporary files. Revert the scoped harness
change to restore the predecessor. No cluster teardown, provider reset,
baseline rollback or registry operation is needed.

## Interfaces and dependencies

The full example retains its existing output names and sensitive protections.
Use the existing testutil copy, Terratest, Go, OpenTofu and conftest stack. No
published API or deployment depends on this harness repair.

## Revision note

2026-12-27. Drafted the prerequisite after the private fixture experiment
revealed independent aggregate test defects on the proposed base. Review added
explicit null inputs, per-reference checks and sensitivity metadata assertions
to prevent vacuous success.

2026-12-27. Recorded the approved syntax exception, red controls and focused
render evidence. Full gates remain with the designated gate runner.

2026-12-29. Assessment 8174236272 reproduced two defects. A child process
exposed a generated marker in a failed reference assertion. Replacing a Traefik
namespace path with a disabled CNPG namespace left counts consistent and
incorrectly passed. The child process keeps failure output private and checks
the diagnostic category and marker absence. The revised tests compare the
complete reviewed path inventory and exercise omitted feature switches. They
restore the mutated count and repeat the original check. Each workspace now
registers a final absence check before the cleanup helper runs.

The focused review run used `go test -p 1 -parallel 1 -v -count=1 -timeout 8m`
with the two child controls, wrapper defaults, aggregate render, disabled
features, null Vault inputs, restored counts and output policy selected. All
eight passed in 48.115 seconds with no skips. All six copied module directories
were independently confirmed absent afterwards.

2026-12-29. Assessment 8174701908 identified that a missing example could mask
incomplete removal of its parent workspace. An isolated child left a CNPG
sibling behind and the original assertion accepted that mutation. The new
observer removes the exact example suffix from the path and checks the entire
copied module root with `Lstat`. It never deletes anything. The check registers
before setup so that the last-in, first-out cleanup stack runs the owner first.
Preserve this order when the separate fixture PR adds its own `t.TempDir` for
the enclosing repository tree. That owner is responsible for removing its own
root, including the fixture copy.

The focused rerun selected `TestPartialWorkspaceRemoval`,
`TestPlatformRenderModuleRendersManifests` and
`TestPlatformRenderModuleOutputPolicy` with `go test -p 1 -parallel 1 -v`,
`-count=1` and `-timeout 8m`. All three passed in 9.314 seconds without skips.
Both real copied roots were independently confirmed absent. The above eight
full gate receipts apply to `a054ae6` only. The repeat is recorded below.

The cleanup repair at `bdbce2d` passed all eight gates with Python 3.12. The
staged tree before formatting was `4feb8537`. Formatting, format checking,
lint, tests, platform rendering, Markdown lint, Nixie and spelling exited zero.
The Python suite passed 695 tests. The three skips were confined to the
optional checks in `scripts/tests/test_codescene_rules.py`. The rendering suite
passed 24 cases including subtests in 68.274 seconds without skips. These
included the partial removal control. A separate check found all 19 distinct
copied module roots absent, including a check for dangling links. The hosted
build and CodeScene check passed on this revision.
