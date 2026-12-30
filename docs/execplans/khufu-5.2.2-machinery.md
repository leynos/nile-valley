# Detect copied validation infrastructure (5.2.2)

Status: Draft implemented. Retirement evidence outstanding.

## Purpose

Check a proposed consumer commit for copied operators and cluster commands.
Allow Khufu delegates, application tests and documentation.

## Conformance basis

Khufu `bf4d5c35825d6f0ea357abf00ff3b38db3ac83be`, roadmap 5.2.2 and design §4.2
constrain the review surface to consumer infrastructure. The 5.2.1 branch at
a7bce89 supplies committed-input handling conventions. Its real approval check
remains blocked. Never infer adoption from a clean scan.

## Context and orientation

The 5.2.1 checker compares pinned files with approved inputs. This check must
instead see the candidate under review. Use Plumbum and pytest in `scripts` and
`scripts/tests`. The drift plan allowed 370 lines for a reader, comparator and
tests. Here the classifier needs distinct handling for scripts, Make recipes,
modules and manifests.

## Constraints

Stay offline. Never print file contents or execute consumer code. No release
authorization or changes to consumers.

## Tolerances (exception triggers)

Use `git diff --numstat a7bce89`, counting additions less deletions by file.
Allow 390 code lines including tests, 60 guide lines and zero configuration
lines. Exclude ExecPlans. Stop for excess or new dependencies.

## Risks

A raw word search could reject a comment or a harmless application test.
Restrict matching to infrastructure paths and command positions. Static
analysis cannot prove arbitrary dynamically constructed commands safe. Bound
input and refuse a scan that cannot read the selected files.

## Progress

- [x] 2026-12-30 12:25 UTC. Reviewed candidate selection and exemptions.
- [x] 2026-12-30 12:31 UTC. M1. Check repository candidates and exercise four
      real snapshots.
- [ ] M2. Confirm clean results after retirement of the legacy paths.

## Surprises and discoveries

The four 5.1.1 source snapshots lack root application contracts. The scan can
identify legacy machinery independently of pin qualification.

## Decision log

Independent review required the exact proposed revision, since scanning only
the approved baseline would miss a newly introduced copy. Accept an explicit
full Git object identifier. Never fall back to a branch tip.

## Verification plan

M1 assumes Git reports exact tracked names and immutable object bytes. Use a
real temporary repository and commit allowed inputs first, then a violation.
Report the path and category without source text. Check the original revision
again. Exercise all three forbidden classes and allowed documentation,
application checks and a thin delegate. Missing commits must fail. Finite tests
establish policy examples only.

```sh
uv run --with pytest --with plumbum --with cyclopts python -m pytest -q scripts/tests/test_estate_machinery.py
make fmt
make check-fmt
make lint
make test
make markdownlint
make nixie
```

The first command must fail before implementation for the absent scanner, then
pass. Run the new script from each local consumer repository with the full
commit from `validation-estate.toml`. Record findings separately from gate
outcomes. Use pytest to cover this proposed scenario.

```gherkin
Feature: Consumer scope
  Scenario: A new helper shells out to kind
    Given a committed thin delegate
    When the proposed commit adds a direct kind command
    Then only the proposed revision fails
```

M2 requires all four migrated repositories to pass. Revert the scanner commit
to roll back M1. There are no persistent effects in the scanned repository.

## Outcomes and retrospective

The first run failed to import the missing scanner. Review identified a missed
shell string. Its regression failed before the repair, then all 16 cases
passed. Run the developer guide command from each consumer with the exact 5.1.1
candidate pin. Episodic reported 6 files, Ghillie 12, Wildside 13 and Corbusier
9. Each exited 1. All four contain reserved modules under `scripts/local_k8s`.
These are legacy findings. The initial scan incorrectly classified Wildside's
test fixtures. Exempting its `unittests` directory removed that false positive.
A regression case keeps this exemption alongside direct command detection.

Revision note. Review distinguished the proposed revision from approved release
pins and required explicit allowed examples.

Revision note. Real candidate scans narrowed the policy for application tests.
M2 still requires the post-migration scans.
