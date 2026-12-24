"""The command a team would put into CI, and the process that answers one line at a time."""
import json
import os
import subprocess
import sys

import pytest
from helpers import ROOT, made, sample

from switchcheck.exchange import DoesNotFit, check
from switchcheck.worker import answer, describe


def run(*args):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    return subprocess.run([sys.executable, "-m", "switchcheck", *map(str, args)], capture_output=True, text=True, check=False, env=env)


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    return sample(tmp_path_factory.mktemp("full"))


def test_fails_on_the_sample_with_and_without_the_rules(files, tmp_path):
    out = tmp_path / "results.json"
    draft = run(*files, "--draft", "--defs", ROOT / "defs/v2.yaml", "--json", out)
    assert draft.returncode == 1, draft.stderr
    results = json.loads(out.read_text())
    assert len({r["person"] for r in results}) == len(results) == 206
    assert {r["person"] for r in results if r["changed"] == "answer"} >= {"P-014", "P-031", "P-077", "P-090"}
    assert run(*files).returncode == 1


def test_passes_when_both_files_hold_the_same_data(tmp_path):
    same = run(*sample(tmp_path, "--faultless"))
    assert same.returncode == 0, same.stdout + same.stderr
    assert "PASS" in same.stdout


def test_says_no_number_where_there_is_none(files):
    assert "P-090: average income 3900.00 -> no number (180 of 330 days needed), answer yes -> none" in run(*files).stdout


def test_two_versions_of_the_definitions(files):
    done = run(files[0], "--defs", ROOT / "defs/v1.yaml", "--against", ROOT / "defs/v2.yaml")
    assert done.returncode == 1 and "P-052: average income 3706.67 -> 3206.67" in done.stdout


def test_a_file_that_cannot_be_read_is_not_a_failed_gate(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    assert run(bad, bad).returncode == 2


def test_the_schema_is_checked_on_this_side_and_errors_do_not_repeat_data():
    side = made([("2026-01-01", 100, "in", "SECRET SHOP")])
    side["records"][0]["cents"] = 1.5
    reply = answer(json.dumps({"op": "compare", "id": 4, "person": "A", "mode": "suppliers", "left": side, "right": side}))
    assert reply == {"id": 4, "ok": False, "error": "DoesNotFit: job.left.records[0].cents: expected integer"}
    with pytest.raises(DoesNotFit):
        check("record", {})
    assert answer("not json")["ok"] is False
    assert set(describe()["definitions"]) == {"v1", "v2"}
