# Check consumer delegate readiness (5.3.1)

Status: Draft checks implemented. Consumer migration remains blocked.

## Purpose

Check that the four existing preview Make targets can survive migration as thin
Khufu calls. Refuse mixed or unsupported legacy selectors before invocation.
Keep active consumer targets unchanged until parity.

## Conformance basis

Khufu `bf4d5c35825d6f0ea357abf00ff3b38db3ac83be`, roadmap 5.3.1, design §§4.2,
9 and 16 and ADR 0002 fix the command surface and substrate. Nile Valley #216 at
`f1c4794` implements the prerequisite 5.2.2 scan. It still reports legacy
machinery in all four snapshots.

## Context and orientation

CodeGraph found the machinery scanner and no delegate policy. Each root
Makefile at the 5.1.1 pins invokes `scripts/local_k8s.py` from targets
`local-k8s-up`, `local-k8s-down`, `local-k8s-status` and `local-k8s-logs`. Only
Episodic passes `LOCAL_K8S_ENGINE` and `LOCAL_K8S_PROVIDER`, defaulting to
Docker and k3d. Ghillie requests continuous logs. The 2.6.4 owner confirmed
that the proposed contract will not switch those targets yet. The previous
scanner allowed 390 code lines for several file types. A narrow Make check and
selector policy need less.

## Constraints

Read Git objects without running consumer Makefiles. No provider selection,
publication, change to a consumer or release approval. A static check cannot
establish actual execution. Use separate consumer pull requests after
qualification.

## Tolerances (exception triggers)

Use `git diff --numstat f1c4794` and additions less deletions by file. Allow
310 code lines including tests, 55 guide lines and zero configuration lines.
Exclude ExecPlans. Stop for excess or any change to the substrate.

## Risks

A recipe containing a Khufu string may also run arbitrary infrastructure.
Accept only direct literal commands in the documented simple recipe shape.
Reject unsupported forms for manual review. Preserve independent application
targets. Interactive log following cannot be silently retained.

## Progress

- [x] 2026-12-30 12:47 UTC. Reviewed the four target sets and edge cases.
- [x] 2026-12-30 12:50 UTC. M1. Check direct delegation and the temporary
      translation rules.
- [ ] M2. Exercise separate consumer migrations using a qualified release.

## Surprises and discoveries

Episodic has incompatible defaults even when the caller supplied nothing.
Remove these defaults at migration so absence remains distinguishable from an
explicit unsupported request.

## Decision log

Review required explicit mappings. No selectors means no translation. For
Episodic only, consume the complete Podman and kind pair without forwarding
either. Refuse partial, mixed with replacement configuration, or unsupported
selectors. Map Ghillie's continuous request to an explicitly documented finite
logs query. Retire translation at 5.3.2 after migration.

## Verification plan

M1 trusts Git to resolve committed bytes and treats target shape as a necessary
preparation check only. Commit valid examples first and mutate one target at a
time. Exercise direct commands, missing targets, mixed recipes, unsupported
selectors and the bounded logs rule.

```sh
uv run --with pytest --with plumbum --with cyclopts python -m pytest -q scripts/tests/test_estate_delegates.py
make fmt
make check-fmt
make lint
make test
make markdownlint
make nixie
```

The focused suite must fail on the absent module, then pass. Exercise this
proposed scenario in pytest and inspect the four 5.1.1 commits independently.

```gherkin
Feature: Consumer delegation
  Scenario: An old caller chooses a different provider
    Given an Episodic preview request
    When the request selects k3d
    Then translation fails before any command runs
```

M2 requires executable validation of all four target sets and rejection paths
against a verified release. Revert M1 to remove these checks only.

## Outcomes and retrospective

The initial run failed to import the absent module. A second command after a
comment escaped the first classifier and failed its regression before the
repair. All 25 tests then passed. The guide command exited 1 at each 5.1.1
candidate commit. Each reported up, down, status and logs. The checks share the
committed-file reader with 5.2.2. No entry point was replaced.

Revision note. Review distinguished selector absence, explicit refusal and the
removal milestone. M2 still requires real consumer changes.

Revision note. M1 records the actual four refusals and the multi-command
regression. M2 needs verified installed release behaviour.

Revision note. Review found that direct application overrides bypassed static
checks. Two failing examples now pass. Resource-level operations do not bind an
application via `--app`. The real migration must independently check the plan,
environment and job identities.
