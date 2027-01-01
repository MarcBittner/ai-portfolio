"""Only the signed file starts. Each refusal is tried against the page's own check code."""

import pytest
from helpers import node, run

pytestmark = pytest.mark.skipif(not node(), reason="node is not installed")


def test_every_wrong_file_or_list_is_refused():
    result = run([node(), "tests/refusals.mjs"])
    assert result.returncode == 0, result.stdout + result.stderr


def test_a_build_time_in_the_source_stops_the_build():
    result = run([node(), "tests/twice.mjs"])
    assert result.returncode == 0, result.stdout + result.stderr
