"""The scripts' documented examples must run and produce what they claim.

Repository policy is that function documentation carries an example
showing usage and outcome. An example that has drifted from the code is
worse than none, so every example in each discovered script and each
support module of this suite is executed here.

Not every module under `scripts`, which is what this said and is not
what happens: the suite's own test modules are pytest's to import and
their examples do not run at all, as the walk's exclusion and the
`--doctest-modules` note below both record.

This module holds the questions about coverage: that the walk finds what
is on disk, that it leaves the suite to pytest, and that every discovered module
has examples that hold. Where those examples are allowed to write
is :mod:`scripts.tests.test_gate_script_docs_host_writes`, and the
proof that the write rules bite is
:mod:`scripts.tests.test_gate_script_docs_rules`.
"""

from __future__ import annotations

import pytest

from scripts.tests.gate_script_docs_support import (
    GATE_MODULES,
    NOT_OURS_TO_IMPORT,
    PACKAGE_ROOT,
    REPOSITORY_ROOT,
    SUITE_SUPPORT_MODULES,
    SUPPORT_SUFFIX,
    run_examples,
)


def test_the_discovered_set_is_exactly_the_eligible_files() -> None:
    """Discovery is compared against an independently built answer.

    `_module_names` is one expression, and a test that called it and
    agreed with itself would assert nothing. This builds the expected
    set the other way round, from the files on disk, so a change to
    either has to be made in both places to go unnoticed.
    """
    expected = {
        ".".join(path.relative_to(REPOSITORY_ROOT).with_suffix("").parts)
        for path in PACKAGE_ROOT.rglob("*.py")
        if path.stem not in NOT_OURS_TO_IMPORT
        and "tests" not in path.relative_to(PACKAGE_ROOT).parts[:-1]
    }

    assert set(GATE_MODULES) == expected, (
        f"discovery disagrees with the files on disk: "
        f"missing {sorted(expected - set(GATE_MODULES))}, "
        f"unexpected {sorted(set(GATE_MODULES) - expected)}"
    )


def test_the_walk_leaves_the_suite_to_pytest() -> None:
    """No module this gate imports is one pytest has already imported.

    The walk found every `.py` under `scripts`, which includes the
    thirty-eight modules of this suite. Importing them again under
    `scripts.tests.*` re-runs every module-level statement against a
    second module object, so a fixture registration, a `sys.path` edit
    or a decorator runs twice with the two copies unable to see each
    other.

    It is also a trap rather than merely untidy: three modules here
    import `cmd_mox` at module level, and `conftest` registers its
    plugin only when it is installed, so a narrower invocation may omit
    it. Under such an invocation the second import raises, and this
    gate would report a missing package as a stale example.
    """
    intruders = [name for name in GATE_MODULES if ".tests." in f"{name}."]

    assert not intruders, (
        f"the walk reached {len(intruders)} module(s) of this suite, which "
        f"pytest has already imported: {intruders[:3]}"
    )


def test_the_walk_still_reaches_the_scripts_themselves() -> None:
    """Scoping the walk must not empty it.

    A filter that excluded everything would satisfy the rule above on
    its own, so the two are asserted together. The named module is one
    of the scripts the gate exists for.
    """
    assert len(GATE_MODULES) > 20, GATE_MODULES
    assert "scripts.lint_actions" in GATE_MODULES, GATE_MODULES


@pytest.mark.parametrize("module_name", GATE_MODULES, ids=str)
def test_documented_examples_hold(module_name: str) -> None:
    """Every doctest in the module runs and matches its stated output."""
    outcome = run_examples(module_name)

    assert outcome.held, f"{module_name}: {outcome.verdict} - {outcome.detail}"


def test_the_suite_has_support_modules_to_check() -> None:
    """Discovery of this suite's helper modules is not empty.

    The list it replaces named three by hand. A glob that matched
    nothing would satisfy the parametrised test below by having no cases
    at all, which is the way this coverage was lost the first time.

    Kept beside the equality below rather than folded into it, because
    the two refuse different things. Equality refuses a discovery that
    disagrees with the directory; this refuses a directory and a
    discovery that are empty together, which equality accepts.
    """
    assert SUITE_SUPPORT_MODULES, (
        "no support module was discovered, so the parametrised test below "
        "has no cases and asserts nothing"
    )


def test_the_discovered_support_set_is_exactly_the_helper_files() -> None:
    """Support discovery is compared against an independently built answer.

    `_support_module_names` is one expression, and a test that called it
    and agreed with itself would assert nothing. The expected set is
    built the other way round, from the files on disk, so a change to
    either has to be made in both places to go unnoticed. This is the
    same shape as `test_the_discovered_set_is_exactly_the_eligible_files`
    and for the same reason.

    A floor on the count is not this assertion. Discovery could drop
    every support module but three and still clear a floor, which is
    exactly the silent loss this gate exists to notice: the hand list it
    replaced had three entries while the directory held more.
    """
    here = PACKAGE_ROOT / "tests"
    expected = {
        ".".join(path.relative_to(REPOSITORY_ROOT).with_suffix("").parts)
        for path in here.iterdir()
        if path.is_file() and path.name.endswith(SUPPORT_SUFFIX)
    }

    assert set(SUITE_SUPPORT_MODULES) == expected, (
        f"support discovery disagrees with the files on disk: "
        f"missing {sorted(expected - set(SUITE_SUPPORT_MODULES))}, "
        f"unexpected {sorted(set(SUITE_SUPPORT_MODULES) - expected)}"
    )


@pytest.mark.parametrize("module_name", SUITE_SUPPORT_MODULES, ids=str)
def test_a_support_module_of_this_suite_holds_its_examples(module_name: str) -> None:
    """This suite's own helpers are checked, unlike its test modules.

    `scripts/tests` holds two kinds of file and the walk's exclusion
    treated them as one. A test module is pytest's: importing it again
    under a dotted name runs its registrations a second time against a
    second module object. A support module is an ordinary library the
    test modules import, nothing else claims it, and its examples are as
    much documentation as any script's.

    The hand list this gate replaced named three support modules and ran
    them. The walk dropped the whole directory, and the exclusion's
    stated replacement, `--doctest-modules` on the suite's own
    invocation, does not exist: no pytest invocation in this repository
    passes that flag and there is no configuration file to carry it.
    Twenty-eight example lines stopped running and the gate reported
    nothing, which is the failure this whole file exists to prevent
    happening to the scripts.

    Run through `run_examples` rather than a separate importer, so these
    get the same scratch directory and the same environment restore as
    everything else.
    """
    outcome = run_examples(module_name)

    assert outcome.held, f"{module_name}: {outcome.verdict} - {outcome.detail}"
