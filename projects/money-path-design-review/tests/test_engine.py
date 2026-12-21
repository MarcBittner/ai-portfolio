import copy

import pytest

from mpdr import engine, llm


def d(name="premium-ledger"):
    return copy.deepcopy(engine.DESIGNS[name])


def ids(result):
    return {f["rule"] for f in result["findings"]}


def test_weights_change_the_winner():
    design = d()
    base = engine.rank(design)[0]["option"]
    cost_only = engine.rank(design, {"speed": 0, "scalability": 0, "reliability": 0, "cost": 5, "maintainability": 0})[0]["option"]
    assert base == "outbox-postgres" and cost_only == "outbox-postgres"
    scale_only = engine.rank(design, {"speed": 0, "scalability": 5, "reliability": 0, "cost": 0, "maintainability": 0})[0]["option"]
    assert scale_only == "event-log"


def test_non_idempotent_option_is_gated_whatever_the_weights():
    rows = engine.rank(d(), {"speed": 0, "scalability": 5, "reliability": 0, "cost": 0, "maintainability": 0})
    saga = next(r for r in rows if r["option"] == "sharded-saga")
    assert not saga["eligible"] and "post twice" in saga["gates"][0]
    assert rows[-1]["option"] == "sharded-saga"


def test_capacity_gate_names_both_numbers():
    gates = engine.gates(d("claims-payout"), d("claims-payout")["options"]["batch-rerun"])
    assert any("150 tps is below the 300 tps" in g for g in gates)


def test_chosen_below_top_gets_a_decision_finding():
    assert "A-DEC-001" in ids(engine.review(d()))
    assert "A-DEC-001" not in ids(engine.review(d("claims-payout")))


def test_each_missing_practice_maps_to_its_own_finding():
    design = d("claims-payout")
    got = ids(engine.review(design))
    assert {"Q-TEST-001", "Q-OBS-001", "Q-OPS-001", "Q-SEC-001"} <= got
    assert "Q-TEST-002" not in got


def test_gated_choice_is_rejected_and_plan_leads_with_the_gate():
    design = d("claims-payout")
    design["chosen"] = "batch-rerun"
    r = engine.review(design)
    assert r["decision"]["verdict"] == "reject"
    assert r["plan"]["phases"][0]["phase"].startswith("Gate")


def test_clean_option_is_approved():
    design = d("claims-payout")
    design["options"]["outbox-postgres"]["practices"] = dict.fromkeys(engine.PRACTICES, True)
    assert engine.review(design)["decision"]["verdict"] == "approve"


def test_plan_compares_work_to_the_deadline():
    design = d("claims-payout")
    design["deadline_weeks"] = 1
    p = engine.review(design)["plan"]
    assert not p["fits"] and p["slack_days"] == 5 - p["days_needed"]


def test_bad_input_is_rejected():
    design = d()
    design["chosen"] = "nope"
    with pytest.raises(ValueError):
        engine.review(design)
    with pytest.raises(ValueError):
        engine.rank(d(), dict.fromkeys(engine.AXES, 0))


def test_adr_lists_options_and_conditions():
    design = d()
    text = engine.adr(design, engine.review(design))
    assert "Verdict: approve with conditions" in text and "- 1. outbox-postgres" in text and "Q-TEST-001:event-log" in text


def test_llm_reply_with_invented_number_is_rejected(monkeypatch):
    result = engine.review(d())
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("This will cut cost by 77 percent.", "fallback", "cpu model"))
    out = llm.explain(result)
    assert not out.grounded and out.text == llm.template(result)


def test_llm_grounded_reply_is_kept(monkeypatch):
    result = engine.review(d())
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("Outbox wins on reliability.", "fallback", "cpu model"))
    assert llm.explain(result).text == "Outbox wins on reliability."
