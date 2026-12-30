# Bound the four-consumer regression matrix (5.1.3)

Status: Draft policy implemented. Live execution is blocked.

## Purpose

Define which CI jobs must finish before a release can be considered for
support. A missing smoke result, a stale consumer revision or a skipped
coexistence check must prevent a complete evidence set.

## Conformance basis

Khufu `bf4d5c35825d6f0ea357abf00ff3b38db3ac83be`, roadmap 5.1.3, design §§3.1,
7.4, 8.6 and 15.2 and ADRs 0001 to 0004 constrain this task. Nile Valley #214 at
`ac4e808` supplies the exact source inventory from 5.1.1. Khufu #86 addresses
5.1.2 but disables fresh foreground work.

## Context and orientation

The 5.1.1 plan covers fixture identity only. CodeGraph found workflow matrix
checks but no consumer scheduler or receipt evaluator. Add a pure scheduling
module and tests to the existing CI suite under `scripts/tests`. Do not
reimplement commands, environment control or validation in Nile Valley. The
inventory plan allowed 130 code lines for data checks. This task adds case
generation, resource sequencing and evidence comparison.

## Constraints

Keep a single active case. Retain the fixed rootless substrate and profile
limits. No network access, provisioning, installation, release tag, mutation of
the estate or support verdict from synthetic observations.

## Tolerances (exception triggers)

Use `git diff --numstat ac4e808` and count additions less deletions by file.
Allow 390 lines of code including tests, 60 documentation lines and no
configuration changes. Exclude ExecPlans. Stop for excess, a new executor or
any assumption that foreground execution is already available.

## Risks

A correct receipt for another candidate proves nothing. Bind observations to
the wheel, source, platform, fixtures and all four consumer pins. Preserve the
distinction between ordinary contract checks and a qualification run. Do not
start a successor after a failed or incomplete teardown.

## Progress

- [x] 2026-12-30 12:33 UTC. Reviewed requirements and foreground limitations.
- [x] 2026-12-30 12:40 UTC. M1. Exercise serial scheduling and evidence checks
      in CI.
- [ ] M2. Connect the qualified runner and prove resource limits on the host.

## Surprises and discoveries

The foreground replay witness in #86 exercised an active manager and explicitly
did not admit fresh work. Hiding a runtime path cannot discharge M2. No
approved release exists in #214.

## Decision log

Review required both cold and existing-environment coverage, explicit
exclusions and pairwise coverage across capability, environment mode and
service profiles. Require disposable smoke for every application and a single
shared ingress run for all four. Keep Wildside free of data services. Add
targeted combinations covering the missing pairs.

## Verification plan

M1 assumes a trusted runner eventually returns authenticated terminal reports
after enforcing the selected budget and teardown policy. The scheduler cannot
authenticate a report. Use in-memory receipts only for its tests. A report must
match the next requested case and exact candidate and contain success for
required operations. Compare finite projections against the full pairwise set.
Enumerate missing cases, altered identities, skipped outcomes and incomplete
cleanup. A wrong observation must prevent later dispatch.

```sh
uv run --with pytest python -m pytest -q scripts/tests/test_estate_matrix.py
make fmt
make check-fmt
make lint
make test
make markdownlint
make nixie
```

The focused suite must fail for the missing scheduler first. Require all
examples to pass after implementation. Use pytest to cover this scenario.

```gherkin
Feature: Qualification coverage
  Scenario: A smoke result belongs to a previous candidate
    Given the four pinned consumer checkouts
    When one receipt names a different platform
    Then no complete evidence set is returned
```

M2 requires an approved installation, real rootless kind, the four contracts,
ingress, host budgets and a qualified execution mode. Recheck both platform
installation paths, domain operations, cleanup and evidence before recording
support. Revert M1 to remove the policy without touching any cluster. Preserve
incomplete M2 evidence for diagnosis.

## Outcomes and retrospective

The first run failed to import the missing module. Review added the dependency
lock, fixture schema and fixture source revision to candidate identity.
Removing the identity comparison then failed all eight stale identity tests for
the expected missing refusal. Restoring it passed all 19 focused cases. The
tests use candidate source pins from #214 with synthetic build identities. No
live run is claimed.

Revision note. Review added pairwise completeness, identity and teardown
checks. Foreground execution still blocks M2.

Revision note. M1 now binds all eight identity fields and records the negative
control. The coordinator and live checks remain in M2.
