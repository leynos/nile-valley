# Detect Khufu estate drift (5.2.1)

Status: Draft implementation. Pending live matrix acceptance.

## Purpose

Compare a specific consumer checkout against its approved release, contract
version and effective platform. Report which expected value was missed. A
missing approval must fail the check before any installation or mutation.

## Conformance basis

Khufu `bf4d5c35825d6f0ea357abf00ff3b38db3ac83be`, roadmap 5.2.1 and design §4.3
require central comparison. ADR 0001 fixes the exact toolchain fields. Nile
Valley #214 at `ac4e808` supplies candidate observations for task 5.1.1.
Approved release data remains unavailable. Khufu #69 documents workspace pins
and #84 owns lock parsing and effective fingerprints.

## Context and orientation

The 5.1.1 plan covers fixture digests and candidates only. CodeGraph found
fixture drift and module pin tests but no release comparator. Reuse
`scripts/tests`, Plumbum and Cyclopts from the scripts test target. Run the
checker in the verified Khufu environment. No separate parser for its lock. The
previous estate plan allowed 130 code lines for data checks. This task adds
committed-file access, a command and integration tests.

## Constraints

Stay offline. Never run consumer scripts or expose observed file contents. Keep
release qualification separate. Do not select an unapproved release.

## Tolerances (exception triggers)

Use `git diff --numstat ac4e808`, additions less deletions. Allow 370 lines of
code for checker and tests, 70 guide lines and zero configuration lines.
Exclude ExecPlans. Stop for excess, a changed bootstrap format or any need to
relax release checks.

## Risks

A correct file from the wrong revision is misleading. Read committed files from
the verified object. Different effective settings can change a platform
fingerprint without changing its lock. Check both values using Khufu's
installed reader. Missing fixtures in the real estate prevent positive
acceptance but allow negative controls.

## Progress

- [x] 2026-12-30 12:18 UTC. Reviewed the boundary and predecessor evidence.
- [x] 2026-12-30 12:23 UTC. M1. Add offline comparisons and exercise each
      divergent input.
- [ ] M2. Run the central matrix on approved inputs.

## Surprises and discoveries

Khufu #84 deliberately refuses to load an unqualified lock. Its fingerprint
depends on effective public settings. A raw file digest cannot replace it.

## Decision log

Review required actual revision and platform observations. Use Git to bind
files to the approved commit and the installed Khufu reader to calculate both
digests. The caller supplies public configuration and the relative bootstrap
path. Keep the candidate manifest unchanged until promotion.

## Verification plan

M1 assumes Git identifies immutable commits and a trusted installation provides
`khufu.platform.resources.load_lock()`. Exercise real temporary Git
repositories and inject only the platform observation in unit tests. Use an
explicit test-only approved inventory. The current estate must fail without
approval. Verify the four recorded consumer commits independently. Never report
the passing test fixture as adoption.

```sh
uv run --with pytest --with plumbum --with cyclopts python -m pytest -q scripts/tests/test_estate_drift.py
make fmt
make check-fmt
make lint
make test
make markdownlint
make nixie
```

The focused suite must first fail for the missing checker, then pass. Require
exact equality on each baseline field including the schema integer, reject
missing files, approval or revision mismatch, and change one pin, schema, lock
digest or fingerprint at a time. Assert the expected baseline appears and the
divergent value is absent. Finite partitions cover this comparison. Use pytest
for the following proposed scenario.

```gherkin
Feature: Estate drift
  Scenario: Consumer changed its bootstrap
    Given a committed workspace and a qualified platform
    When its wheel digest differs from the approved release
    Then the check fails with the expected digest
```

M2 needs all four CI runs with a qualified release and the actual matrix. A
missing dependency blocks that result. Revert the checker commit to recover M1
without changing any pin or consumer.

## Outcomes and retrospective

The focused command first failed with an import error for the absent checker.
All 17 cases passed after implementation. The actual candidate rejected
approval with exit 1. Git object checks at all four recorded revisions found
neither root declaration. Those missing files and the unqualified lock block
live comparison. No release acceptance is claimed.

Revision note. Independent review added revision binding and direct platform
observation to M1, keeping M2 dependent on the real release.

Revision note. M1 distinguishes committed inputs from edited files and the
shared approval reader from platform observation. M2 needs real pins.
