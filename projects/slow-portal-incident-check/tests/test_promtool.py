import os
import shutil
import subprocess
from pathlib import Path

import pytest

from portalcheck import promrules

PROMTOOL = os.environ.get("PROMTOOL") or shutil.which("promtool")
HERE = Path(__file__).parent


def test_the_rule_file_matches_the_rules_in_code():
    assert promrules.PATH.read_text() == promrules.text()


@pytest.mark.skipif(not PROMTOOL, reason="promtool is not installed")
@pytest.mark.parametrize("args", [["check", "rules", str(promrules.PATH)], ["test", "rules", "alerts.test.yml"]])
def test_promtool(args):
    done = subprocess.run([PROMTOOL, *args], cwd=HERE, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
