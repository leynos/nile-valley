# Verify retirement across the estate (5.3.2)

Status: Draft checks implemented. Deletion is blocked.

## Purpose

Report which application still has an independent preview implementation and
whether the proposed Khufu checkout refers back to a legacy helper. Refuse
partial scans. Never delete working consumer infrastructure before parity.

## Conformance basis

Khufu `bf4d5c35825d6f0ea357abf00ff3b38db3ac83be`, roadmap 5.3.2, design §§4.2
and 16 and ADR 0002 prohibit the alternative providers. Nile Valley #216 and
the 5.3.1 candidate at 743ee69 identify existing machinery and original Make
targets. Actual parity is outstanding.

## Context and orientation

Reuse `scripts/estate_machinery.py` and `scripts/estate_delegates.py` for
static evidence. The first detector recognizes modules inside packages but a
single `scripts/local_k8s.py` can survive outside one. The second covers only
consumer target shape. The prior 5.3.1 plan allowed 310 code lines. A complete
check across five source trees needs a similar bound.

## Constraints

Read local committed Git objects only. Never invoke consumer code, run
clusters, switch targets or edit repositories. A successful static scan cannot
authorize deletion or certify arbitrary execution paths.

## Tolerances (exception triggers)

Use `git diff --numstat 743ee69`. Count additions less deletions by file. Allow
360 code lines including tests, 55 guide lines and zero configuration lines.
Exclude ExecPlans. Stop for excess, a new runtime dependency or any need to
touch active helpers.

## Risks

One clean consumer could mask a missing checkout. Require all four names, their
full immutable revisions and an explicit Khufu commit. Surface missing objects
as a refusal. Keep documentation and application tests exempt. Static
recognition is incomplete for constructed commands.

## Progress

- [x] 2026-12-30 12:52 UTC. Reviewed underlying detectors and dependencies.
- [x] 2026-12-30 13:03 UTC. M1. Check all five source snapshots and identify
      remaining blockers.
- [ ] M2. Remove legacy infrastructure after four independent migrations.

## Surprises and discoveries

Every current consumer still calls the same helper path. No migration or
removal can be inferred from its application contract alone.

## Decision log

Review required detection of indirect Python invocation from Khufu. Check its
production sources separately from consumer machinery. Retain independent
per-consumer findings and rerun after each proposed change.

## Verification plan

M1 assumes Git supplies immutable blobs. Exercise local Git repositories with
clean consumer delegates and a separate Khufu source tree. Add one violation at
a time, require an explicit refusal, then select the original commit and
require success. Check missing members, stale revisions, a legacy script,
Docker and k3d, and a Khufu reference to the old helper.

```sh
uv run --with pytest --with plumbum --with cyclopts python -m pytest -q scripts/tests/test_estate_retirement.py
make fmt
make check-fmt
make lint
make test
make markdownlint
make nixie
```

The focused suite must fail before implementation, then pass. Include this
scenario in pytest and run the same checker against the 5.1.1 pins.

```gherkin
Feature: Legacy retirement
  Scenario: One obsolete provider survives
    Given four proposed migrations
    When one consumer still launches k3d
    Then the estate cannot pass retirement checks
```

M2 requires four passing real migrations, successful cohabitation, tested
deletion safety, a qualified release and separate retirement changes in the
consumer repositories. Revert M1 to remove the checker. It leaves no state in
the checked repositories.

## Outcomes and retrospective

The first run failed to import the missing checker. All eleven focused cases
passed. The Python checker inspected the four 5.1.1 pins and Khufu #94 at
`b4c5f4a362432c412d511a04492a9ff02e419c3c` in local bare repositories using
Python 3.14. It reported Corbusier, Episodic, Ghillie and Wildside. The probe
exited 1. This is the expected pre-migration failure. No runtime trace or
retirement is claimed.

Revision note. Review added detection of Khufu references and missing members.
M2 still requires actual consumer parity.

Revision note. M1 records the four actual refusals against the pinned Khufu
proposal. M2 still requires independent parity and retirement PRs.
