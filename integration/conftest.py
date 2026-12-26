"""Start trusted scenario scripts on ephemeral loopback ports."""

import os
from collections.abc import Callable, Iterator
from contextlib import ExitStack
from pathlib import Path

import pytest
from simulacat.orchestration import start_sim_script, stop_sim_process


@pytest.fixture
def scenario(tmp_path: Path) -> Iterator[Callable[[str, dict], str]]:
    """Own each simulator until the client finishes, including on failure."""
    with ExitStack() as stack:

        def start(name: str, seed: dict) -> str:
            """Return the local URL for the selected scenario."""
            entry = Path(os.environ["SIM_ROOT"]) / f"{name}.ts"
            process, port = start_sim_script(seed, tmp_path, entry)
            stack.callback(stop_sim_process, process)
            return f"http://127.0.0.1:{port}"

        yield start
