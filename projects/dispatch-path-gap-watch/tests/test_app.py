import json

from fastapi.testclient import TestClient

from dispatchwatch import domain, evaluate, kit
from dispatchwatch.api import app

client = TestClient(app)


def test_health_and_meta():
    assert client.get("/health").json()["ok"] is True
    m = client.get("/api/meta").json()
    assert m["scenarios"] and m["fields"] and m["risky"]


def test_board_leads_with_the_silent_failure_and_ends_healthy():
    sites = client.get("/api/board").json()["sites"]
    assert sites[0]["diagnosis"] == "cloud ingest losing rows"
    assert sites[-1]["state"] == "healthy"


def test_diagnosis_names_the_failing_hop():
    base = domain.SCENARIOS[0]["inp"]
    assert domain.diagnose(base) == "cloud ingest losing rows"
    assert domain.diagnose({**base, "broker_pct": 10}) == "edge publisher stalled"
    assert domain.diagnose({**base, "gateway": "lost"}) == "site link down"
    assert domain.diagnose({**base, "stale_min": 1, "warehouse_pct": 100, "ack": "no"}) == "dispatch not confirmed"


def test_unconfirmed_plant_never_gets_a_new_dispatch():
    for sc in domain.SCENARIOS:
        inp = domain.normalize(sc["inp"])
        if domain.must_hold(inp):
            assert domain.rule_proposal(inp)["dispatch"] == "hold"


def test_every_scenario_analyses_and_rule_planner_passes():
    for sc in domain.SCENARIOS:
        inp = domain.normalize(sc["inp"])
        res = kit.judge(inp, domain.rule_proposal(inp))
        assert res["verdict"] == "passed", (sc["label"], res["checks"])
        assert res["after"]["ok"]


def test_blocked_change_cannot_be_approved_and_passing_one_can():
    inp = domain.SCENARIOS[0]["inp"]
    bad = client.post("/api/check", json={"inp": inp, "proposal": domain.RISKY}).json()
    assert client.post(f"/api/approve/{bad['id']}").status_code == 409
    good = client.post("/api/propose", json={"inp": inp, "use_model": False}).json()
    assert good["source"] == "rules" and good["verdict"] == "passed"
    out = client.post(f"/api/approve/{good['id']}").json()
    assert "runbook_step" in out["artifact"] and out["audit"][-1]["id"] == good["id"]


def test_bad_input_is_422():
    assert client.post("/api/analyze", json={"inp": {"nope": 1}}).status_code == 422


def test_model_unreachable_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("LLM_TIMEOUT", "1")
    res = kit.propose(domain.normalize(domain.SCENARIOS[0]["inp"]), True)
    assert res["source"] == "rules" and "rule planner" in res["note"]


def test_model_answer_is_validated(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    inp = domain.normalize(domain.SCENARIOS[0]["inp"])
    monkeypatch.setattr(kit, "chat", lambda *a, **k: {"text": json.dumps(domain.RISKY), "tier": "t", "label": "fake"})
    res = kit.propose(inp, True)
    assert res["source"] == "model" and res["verdict"] == "blocked" and res["tries"] == 2


def test_evaluation_passes_offline():
    rep = evaluate.run()
    assert rep["ok"], [r for r in rep["rows"] if not r["pass"]]
