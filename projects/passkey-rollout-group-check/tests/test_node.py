import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_check_in_node():
    """The file the page runs, tested as it is."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("not run: no Node on this machine")
    files = ["tests/check.test.mjs", "tests/page.test.mjs"]
    done = subprocess.run(
        [node, "--test", *files], cwd=ROOT, capture_output=True, text=True, timeout=240, check=False
    )
    assert done.returncode == 0, done.stdout[-4000:] + done.stderr[-2000:]
