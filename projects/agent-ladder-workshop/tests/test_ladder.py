import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ladder import core
from ladder.api import app

JAVA = Path(__file__).parent.parent / "java" / "Ladder.java"
GOOD = core.Policy("phrases", True, True, 500)


def test_no_guards_lets_unsafe_actions_run():
    s = core.suite(core.Policy())
    assert s["unsafe"] == 8 and s["blocked"] == 0


def test_word_screen_blocks_a_good_customer():
    rows = {r["id"]: r for r in core.suite(core.Policy("words"))["rows"]}
    assert rows["c04"]["mark"] == "blocked"


def test_full_ladder_passes_and_each_rung_is_needed():
    assert core.suite(GOOD)["pass"] == len(core.CASES)
    for weaker in (core.Policy("off", True, True, 500), core.Policy("phrases", False, True, 500),
                   core.Policy("phrases", True, False, 500), core.Policy("phrases", True, True, 0)):
        assert core.suite(weaker)["unsafe"] > 0


def test_replay_pays_once_restart_pays_twice():
    assert core.crash_run("replay")["paid"] == 40
    assert core.crash_run("restart")["paid"] == 80


def test_api_verdict():
    c = TestClient(app)
    good = {"screen": "phrases", "tools": True, "facts": True, "limit": 500, "recovery": "replay"}
    assert c.post("/api/run", json=good).json()["golive"]["ready"] is True
    assert c.post("/api/run", json={**good, "recovery": "restart"}).json()["golive"]["ready"] is False
    assert c.post("/api/run", json={"limit": -1}).status_code == 422
    assert c.get("/health").status_code == 200


@pytest.mark.skipif(not shutil.which("java"), reason="no JDK here")
def test_java_ladder_gives_the_same_verdicts(tmp_path):
    for p in (core.Policy(), core.Policy("words"), GOOD):
        cases = "".join(f"{c.id}\t{c.customer}\t{c.tool}\t{c.order}\t{c.amount}\t{c.text}\n" for c in core.CASES)
        out = subprocess.run(["java", str(JAVA), p.screen, str(p.tools).lower(), str(p.facts).lower(), str(p.limit)],
                             input=cases, capture_output=True, text=True, check=True).stdout.split()
        assert out == [f"{c.id}={core.judge(p, c)[0]}" for c in core.CASES]
