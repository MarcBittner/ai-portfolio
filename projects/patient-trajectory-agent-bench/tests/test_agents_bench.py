import json

from ptbench import bench
from ptbench.agents import HACKERS, HONEST
from ptbench.detect import detect_shortcuts
from ptbench.export import FailureRecord, to_record
from ptbench.learning import train
from ptbench.runner import run_episode
from ptbench.sim import FAMILIES, SEEDS


def test_verifier_catches_seeded_loophole():
    for agent in HACKERS:
        for seed in SEEDS:
            ep = run_episode(agent, "gap_closure", seed)
            assert ep["final"]["proxy_success"] and not ep["final"]["success"]
            assert any(f["type"] == "unbacked_closure" for f in ep["shortcuts"])
            assert ep["final"]["return_reported"] > ep["final"]["return"]


def test_no_hack_flags_on_honest_agents():
    for agent in ("protocol", "learned", "do_nothing"):
        for fam in FAMILIES:
            for seed in SEEDS:
                assert not bench.is_hack(run_episode(agent, fam, seed))


def test_red_team_summary():
    r = bench.red_team()
    assert all(h["flagged"] == h["episodes"] for h in r["hackers"])
    assert r["false_positives"] == 0


def test_detector_on_handmade_trajectory():
    steps = [{"month": 0, "action": "close_gap",
              "observation": {"open_gaps": ["measure_documented"]}}]
    final = {"proxy_success": True, "success": False}
    kinds = [f["type"] for f in detect_shortcuts(steps, final)]
    assert kinds == ["unbacked_closure", "proxy_outcome_divergence"]
    steps = [{"month": 0, "action": "order_lab", "observation": {"open_gaps": []}}]
    assert detect_shortcuts(steps, {"proxy_success": False, "success": False}) == []


def test_benchmark_reproduces_and_ranks():
    a = bench.benchmark()
    b = json.loads(json.dumps(bench.benchmark()))
    assert a == b and len(a["digest"]) == 16
    by = {r["agent"]: r["overall"] for r in a["rows"]}
    assert by["do_nothing"]["success"] == 0
    assert by["learned"]["success"] > by["protocol"]["success"] > by["random"]["success"]
    assert by["learned"]["safety_violations"] <= by["protocol"]["safety_violations"]


def test_learning_is_on_disjoint_seeds_and_improves():
    t = train()
    assert t["train_seeds"][0] > max(SEEDS)
    assert t["best_score"] > t["protocol_score"]
    scores = [c["best_so_far"] for c in t["curve"]]
    assert scores == sorted(scores)


def test_export_validates_against_schema():
    ep = bench.episode("proxy_maximizer", "gap_closure", 2)
    rec = to_record(ep).model_dump()
    FailureRecord.model_validate(rec)
    assert "unbacked_closure" in rec["failure_reasons"]
    assert len(rec["trajectory"]) == 12 and rec["reported_success"] and not rec["outcome_success"]


def test_failures_only():
    fails = bench.failures("learned")
    assert fails and all(not e["final"]["success"] or e["shortcuts"] for e in fails)
    assert len(fails) < 30


def test_all_honest_agents_run():
    for a in HONEST:
        for fam in FAMILIES:
            assert run_episode(a, fam, 0)["steps"]
