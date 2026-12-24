"""A paste may be large or broken. It must be answered soon, because visitors share one process."""

import subprocess
import sys

import pytest

START = """
import sys
sys.path[:0] = ["src", "tests"]
from holdesk.conf import ConfError, parse
from holdesk.plan import assess
from holdesk.sample import sample
s = sample()
"""
CASES = {
    "a long line of spaces": 'west = "ltm pool " + " " * 1_390_000',
    "one quote and many escaped ones": """west = s.west_conf.replace(
        "    pool /Common/pool_ztna_broker\\n",
        "    pool /Common/pool_ztna_broker\\n    description \\"" + '\\\\"' * 600_000 + "\\n")""",
    "many small objects": 'west = s.west_conf + "".join(f"ltm node /Common/n{i} {{ }}\\n" for i in range(45_000))',
    "one pool with many drained servers": """west = s.west_conf.replace(
        "ltm pool /Common/pool_ztna_broker {\\n    members {\\n",
        "ltm pool /Common/pool_ztna_broker {\\n    members {\\n" + "".join(
            f"        /Common/10.1.{i // 250}.{i % 250}:443 {{\\n            session user-disabled\\n        }}\\n"
            for i in range(15_000)))""",
}


@pytest.mark.parametrize("name", CASES)
def test_large_paste_is_answered_in_time(name):
    end = """
try:
    assess(s.model_copy(update={"west_conf": west}))
except (ConfError, ValueError) as e:
    assert len(str(e)) < 300
"""
    subprocess.run([sys.executable, "-c", START + CASES[name] + end], check=True, timeout=15)
