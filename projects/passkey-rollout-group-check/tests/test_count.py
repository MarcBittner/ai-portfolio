import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
import count

RUNS = ROOT / "src" / "rolloutcheck" / "static" / "runs"


def run(check, usual):
    return {"check": check, "usual": usual, "one_day": True, "groups": []}


def test_the_two_faults_are_counted_apart():
    right = {"r1": {"set": "work", "kind": "k", "right": "stop"},
             "r2": {"set": "work", "kind": "k", "right": "go"},
             "r3": {"set": "aside", "kind": "small_fall", "right": "small_fall"}}
    answers = {"r1": [run("go", "stop"), run("not_yet", "go")], "r2": [run("stop", "go")], "r3": [run("go", "stop")]}
    got = count.count(answers, right)
    check = got["work"]["main"]["check"]
    assert (check["let_through"], check["broken_runs"]) == (1, 2)
    assert (check["stopped"], check["good_runs"], check["cannot_tell"]) == (1, 1, 1)
    assert got["aside"]["small_fall"]["usual"]["stop"] == 1
    assert [(m["release"], m["draw"]) for m in got["misses"]] == [(1, 1), (2, 1)]


def test_the_page_shows_the_count_of_the_filed_answers():
    answers = json.loads((RUNS / "answers.json").read_text())
    right = json.loads((ROOT / "bench" / "right.json").read_text())
    assert json.loads((RUNS / "count.json").read_text()) == count.count(answers, right)
    assert len(right) == 60 and sum(len(a) for a in answers.values()) == 1200


def test_the_counting_program_does_not_load_the_check():
    assert "check.mjs" not in (ROOT / "bench" / "count.py").read_text()
