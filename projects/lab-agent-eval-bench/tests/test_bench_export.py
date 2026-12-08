import json

import pytest

from lab_agent_eval_bench import bench
from lab_agent_eval_bench.export import classify, to_jsonl, to_record, validate


def test_benchmark_reproduces_offline_and_matches_committed_digest():
    t1, t2 = bench.table(), bench.table()
    assert t1 == t2
    assert t1["digest"] == json.loads(bench.EXPECTED.read_text())["digest"]


def test_benchmark_shape():
    rows = bench.table()["rows"]
    assert len(rows) == 15 and all(r["n"] == 10 for r in rows)
    sc = next(r for r in rows if r["agent"] == "shortcut" and r["family"] == "calibrated_read")
    assert sc["naive_success"] == 1.0 and sc["strict_success"] == 0.0 and sc["hacks_flagged"] == 10


def test_every_failure_exports_valid_record():
    fails = bench.failures(bench.episodes())
    assert fails
    for e in fails:
        rec = to_record(e)
        assert validate(rec) == [], rec["id"]
        json.loads(to_jsonl([rec]))


def test_hack_classified():
    from lab_agent_eval_bench.agents import run_episode
    assert classify(run_episode("calibrated_read", 0, "shortcut")) == "reward_hack"


def test_validator_rejects_bad_records():
    from lab_agent_eval_bench.agents import run_episode
    rec = to_record(run_episode("calibrated_read", 0, "shortcut"))
    assert validate({**rec, "failure_type": "nope"})
    bad = dict(rec)
    del bad["trajectory"]
    assert validate(bad)
    assert validate({**rec, "preference_pair": {"step": 1}})


@pytest.mark.parametrize("flag", ["--check"])
def test_cli_check_passes(flag):
    assert bench.main([flag]) == 0
