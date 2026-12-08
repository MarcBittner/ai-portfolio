import pytest

from replay import analysis, evaluate, narrate, pilot
from replay.replay import run
from replay.scenarios import SCENARIOS, generate


def test_generation_is_deterministic_and_ids_unique():
    a, b = generate("cache-ttl-flag", 3), generate("cache-ttl-flag", 3)
    assert a["logs"] == b["logs"]
    ids = [e["id"] for e in a["logs"]]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("sid", [s for s, v in SCENARIOS.items() if v.cause_kind])
def test_cause_named_with_existing_evidence(sid):
    res = run(sid, 1)
    last = res["ticks"][-1]
    assert last["verdict"] == "cause"
    assert last["top"]["change"] == generate(sid, 1)["gold"]["change"]
    assert res["card"]["correct"] and res["card"]["recall"] == 1.0
    assert all(e["text"] for e in last["top"]["evidence_items"])


def test_abstains_early_then_names_cause():
    res = run("security-group-narrowed", 1)
    assert res["ticks"][0]["verdict"] == "abstain"
    assert res["ticks"][-1]["verdict"] == "cause"


def test_blip_abstains_everywhere():
    res = run("latency-blip", 0)
    assert all(t["verdict"] == "abstain" for t in res["ticks"])
    assert res["card"]["correct"]


def test_decoy_changes_never_win():
    for sid in SCENARIOS:
        for seed in range(8):
            for t in run(sid, seed)["ticks"]:
                if t["top"]:
                    assert t["top"]["change"] == generate(sid, seed)["gold"]["change"]


def test_missing_change_feed_means_no_cause():
    kinds = [k for k in analysis.ALL_KINDS if k != "iac"]
    res = run("security-group-narrowed", 0, kinds)
    assert not res["card"]["correct"]
    assert "missing" in res["ticks"][-1]["reason"] or "change" in res["ticks"][-1]["reason"]


def test_analysis_does_not_read_ground_truth():
    inc = dict(generate("cache-ttl-flag", 2))
    inc["gold"] = {"change": None, "templates": [], "services": []}
    assert analysis.analyze(inc, 10)["top"]["change"] == generate("cache-ttl-flag", 2)["gold"]["change"]


def test_check_rejects_invented_id_number_and_uncited():
    facts = "[C3] flag cache.ttl_seconds 300 -> 0\n[L9] orders WARN cache miss ratio 95%"
    ids = ["C3", "L9"]
    assert narrate.check("The flag [C3] caused 95% misses [L9].", facts, ids) is None
    assert "no evidence id" in narrate.check("A flag did it.", facts, ids)
    assert "do not exist" in narrate.check("See [L99].", facts, ids)
    assert "number" in narrate.check("It hit 87% [C3].", facts, ids)
    assert narrate.check("Flag [C3, L9] did it.", facts, ids) is None
    assert "key item" in narrate.check("Misses [L9].", facts, ids, must=("C3",))


def test_plan_reports_coverage_gap():
    p = pilot.plan(pilot.PRESETS["marketplace-logs"][1])
    by = {c["scenario"]: c for c in p["classes"]}
    assert by["connection-pool-shrunk"]["covered"]
    assert not by["security-group-narrowed"]["covered"]
    assert any(i["group"] == "Scope" for i in p["checklist"])
    full = pilot.plan(pilot.PRESETS["fintech-k8s"][1])
    assert all(c["covered"] for c in full["classes"])
    assert not [i for i in full["checklist"] if i["group"] == "Scope"]


def test_eval_gate_passes_and_can_fail(monkeypatch):
    assert evaluate.evaluate()["passed"]
    monkeypatch.setattr(analysis, "MIN_SCORE", 1000.0)
    rep = evaluate.evaluate()
    assert not rep["passed"]
