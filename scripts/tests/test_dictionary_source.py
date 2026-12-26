"""Keep local and hosted spelling on an immutable dictionary."""

import re
import subprocess


def test_spelling_command_uses_full_commit() -> None:
    """Check the expanded invocation so an unused pin cannot satisfy the test."""
    command = subprocess.check_output(["make", "-n", "spelling"], text=True)
    assert re.search(
        r'--source "https://raw\.githubusercontent\.com/leynos/agent-helper-scripts/'
        r'[a-f0-9]{40}/data/typos-oxendict-base\.toml"', command
    )
