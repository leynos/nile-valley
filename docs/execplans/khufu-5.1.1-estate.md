# Record the candidate validation estate (5.1.1)

Status: Draft implemented. Release acceptance is blocked.

## Purpose

Give matrix maintainers an immutable starting point for four source checkouts
and the two files defining shared fixtures. An empty release history must never
yield an installable pin. Inspect the root `validation-estate.toml` and run the
checks below to reproduce the distinction.

## Conformance basis

Khufu at `bf4d5c35825d6f0ea357abf00ff3b38db3ac83be`, roadmap 5.1.1, design §§1
and 16 and accepted ADRs 0001 and 0004 govern this work. Task 1.1.1 establishes
release ownership. Phase 4 is outstanding. M1 prepares inputs for that work. M2
needs the four-consumer result and release receipts.

## Context and orientation

Branch `khufu-5.1.1-estate` starts at Nile Valley PR #213, revision
`b6d8df1f0e9ebe132c14a89fa0c81f772c14a34d`, above render harness #212. Its plan
records a canonical bundle and schema in `fixtures/platform`. The developer
guide explains the OpenTofu consumption path. The existing `scripts/tests`
suite runs pytest with jsonschema. No comparable estate manifest budget was
found in the fixture plan.

## Constraints

Keep approved pins absent until qualified. No installation, publishing, cluster
mutation, deployment or new orchestration. Use full commit identifiers. Do not
infer adoption from a source snapshot.

## Tolerances (exception triggers)

Use `git diff --numstat b6d8df1` and count additions less deletions by file.
Allow 130 code lines for a focused pytest contract and negative controls, 50
configuration lines for one manifest and 60 documentation lines for promotion
guidance. These include space for diagnostics. Exclude ExecPlans. Stop for
missing provenance, wider scope or a budget overrun.

## Risks

A branch can move. Capture immutable GitHub commit results. A fixture edit can
invalidate a previously observed digest. Compare both files byte for byte using
SHA-256. Treat any missing release as unavailable.

## Progress

- [x] 2026-12-30 12:05 UTC. Surveyed source revisions and reviewed the design.
- [x] 2026-12-30 12:10 UTC. M1. Check the draft, its source inputs and its
      refusal boundaries.
- [ ] M2. Record an approved release after qualification.

## Surprises and discoveries

GitHub lists no Khufu tags or releases. No approved release can be named.

## Decision log

The independent review required the schema digest alongside the bundle,
negative controls for missing consumers and false approval, and an explicit
promotion procedure. Keep these checks in the existing test suite until the
matrix implements release verification.

## Verification plan

M1 requires exactly Episodic, Corbusier, Wildside and Ghillie and the recorded
Nile Valley revision. GitHub commit lookups establish provenance. For each
repository run `gh api repos/leynos/REPO/commits/HEAD --jq .sha`, replacing
REPO with the lower-case name. A later branch move does not invalidate the
record. Compare `sha256sum fixtures/platform/*.json` against both pins and
repeat on the source revision. Trust Git object identity and standard hashing.

Start with the following command. Observe missing input before creating the
manifest. Repeat after creation and require all cases to pass.

```sh
uv run --with pytest python -m pytest -q scripts/tests/test_validation_estate.py
make fmt
make check-fmt
make lint
make test
make markdownlint
make nixie
```

A positive witness must parse and match all inputs. Remove a consumer, change a
digest and inject approval independently. Each must fail the intended
assertion. Finite cases cover the closed inventory. This suite uses pytest
directly. The proposed behavioural scenario is as follows.

```gherkin
Feature: Candidate estate
  Scenario: No release exists
    Given four source revisions and a fixture bundle
    When the estate is read
    Then no approved release can be selected
```

M2 requires `gh release list -R leynos/khufu`, the verified release artefacts,
matching fixture and platform digests and phase 4 evidence. Update the checks
and pins together. Revert the candidate commit to roll back M1. Preserve the
last approved estate on any subsequent failed promotion.

## Outcomes and retrospective

The focused command first failed with a missing manifest. It then passed nine
cases, including deletion of each consumer, a floating Ghillie reference, both
digest faults and a false approval. Both hashes matched the source files
extracted with `git show` at the recorded commit. No release, compatibility or
adoption claim is made. Full gate results belong in the pull request.

Revision note. The initial review added independent fixture schema verification
and rejection tests to M1. M2 still requires qualification.

Revision note. M1 now records source verification and focused tests. M2 remains
blocked on phase 4 and publication.
