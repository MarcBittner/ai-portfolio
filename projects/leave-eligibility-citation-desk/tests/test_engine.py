import json

import pytest

from gate import engine, evaluate
from gate.domain import BAD_READINGS, CASES
from gw import make_gateway

BY_ID = {c["id"]: c for c in CASES}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_guided_cases(case):
    out = engine.run(case["message"])
    assert out["route"] == ("person" if case["expect"] == "route" else "answer")
    if case["expect"] == "answer":
        assert out["eligible"] == case["eligible"]


def test_every_test_carries_a_citation():
    for case in CASES:
        for program in engine.run(case["message"])["programs"].values():
            assert all(t["cite"] and t["text"] for t in program["tests"])


@pytest.mark.parametrize("bad", BAD_READINGS, ids=lambda b: b["id"])
def test_unsupported_claims_are_refused(bad):
    assert engine.verify(BY_ID[bad["case"]]["message"], bad["fact"], bad["value"], bad["quote"])


def test_cfra_needs_more_than_twelve_months():
    facts = engine.parse("I work in California, I joined 12 months ago, 1,800 hours in the last year, 90 people. Our baby is due.")
    programs = engine.apply_rules(facts)
    assert programs["fmla"]["verdict"] == "yes"
    assert programs["cfra"]["verdict"] == "no"


def test_eval_gate():
    result = evaluate.run()
    assert result["gate"] == "pass", result["wrong_answers"]


def _gateway(monkeypatch, facts):
    srv = make_gateway(json.dumps({"facts": facts}))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    return srv


def test_model_disagreement_goes_to_a_person(monkeypatch):
    message = BY_ID["new-parent"]["message"] + " My old badge said 90 hours."
    srv = _gateway(monkeypatch, {"hours_12mo": {"value": 90, "quote": "90 hours"}})
    out = engine.run(message, use_model=True)
    srv.shutdown()
    assert out["route"] == "person"
    assert any("disagree" in w for w in out["why"])


def test_model_invention_is_dropped(monkeypatch):
    srv = _gateway(monkeypatch, {"site_headcount": {"value": 150, "quote": "there are 150 people"}})
    out = engine.run(BY_ID["missing-fact"]["message"], use_model=True)
    srv.shutdown()
    assert "site_headcount" not in out["facts"]
    assert out["model"]["refused"] and out["route"] == "person"


@pytest.mark.parametrize("reply", ["not json", '{"facts": []}', '{"facts": {"state": 5}}', "[]"])
def test_malformed_model_output(monkeypatch, reply):
    srv = make_gateway(reply)
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = engine.run(BY_ID["new-parent"]["message"], use_model=True)
    srv.shutdown()
    assert out["route"] == "answer"


def test_relative_who_raised_the_employee_is_not_refused_by_code():
    out = engine.run("I work in Ohio and I've been here for 3 years. I worked 1,800 hours in the last 12 months and there are 90 people here. I need to care for my grandma, who raised me.")
    assert out["route"] == "person" and out["answer"] is None
