"""Exercise the real installer over the release metadata and asset routes."""

from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest

from scripts.install_action_validator import (
    ActionValidatorInstallError,
    InstallConfig,
    install_action_validator,
)

NAME = "action-validator_linux_amd64"
CONTENT = '#!/bin/sh\n[ "$1" = "--version" ]\n'
SEED = {
    "owner": "mpalmer",
    "repo": "action-validator",
    "tag": "v0.8.0",
    "name": NAME,
    "content": CONTENT,
}


def config(base: str, tmp_path: Path, tag: str = "v0.8.0") -> InstallConfig:
    """Use the same URL paths as the workflow with a local origin."""
    return InstallConfig(
        url=f"{base}/mpalmer/action-validator/releases/download/v0.8.0/{NAME}",
        checksum_url=f"{base}/repos/mpalmer/action-validator/releases/tags/{tag}",
        local_bin=tmp_path / "bin",
        binary_name=NAME,
    )


def test_install(scenario: Callable, tmp_path: Path) -> None:
    """Verify the asset, install it and exercise the version probe."""
    base = scenario("release-assets", SEED)
    installed = install_action_validator(config(base, tmp_path))
    assert installed == tmp_path / "bin" / "action-validator"
    assert installed.read_text() == CONTENT


class Rejection(NamedTuple):
    """A metadata fault, requested tag and expected installer diagnostic."""

    fault: dict
    tag: str
    message: str


@pytest.mark.parametrize(
    "case",
    [
        Rejection({"digest": "sha256:" + "0" * 64}, "v0.8.0", "SHA256 mismatch"),
        Rejection({"digest": None}, "v0.8.0", "No SHA256 digest"),
        Rejection({}, "missing", "HTTP 404"),
    ],
)
def test_rejection(scenario: Callable, tmp_path: Path, case: Rejection) -> None:
    """Unverifiable downloads must leave no executable."""
    base = scenario("release-assets", SEED | case.fault)
    with pytest.raises(ActionValidatorInstallError, match=case.message):
        install_action_validator(config(base, tmp_path, case.tag))
    assert not (tmp_path / "bin" / "action-validator").exists()
