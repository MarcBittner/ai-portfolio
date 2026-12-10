import json

from fastapi.testclient import TestClient

from gridtrace import domain, evaluate, kit
from gridtrace.api import app

client = TestClient(app)


def test_health_and_meta():
    assert client.get("/health").json()["ok"] is True
    m = client.get("/api/meta").json()
    assert m["scenarios"] and m["fields"] and m["risky"]


def test_board_leads_with_the_stalled_command_and_ends_healthy():
    sites = client.get("/api/board").json()["sites"]
    assert sites[0]["diagnosis"] == "site link down"
    assert sites[-1]["state"] == "healthy"


def test_diagnosis_names_the_stalled_hop():
    got = [domain.diagnose(domain.normalize(sc["inp"])) for sc in domain.SCENARIOS]
    assert got == ["site link down", "controller did not accept", "no power at the meter",
                   "grid operator tunnel down", "in flight", "delivered"]


def test_trace_marks_one_stalled_hop_and_nothing_after_it():
    statuses = [h["status"] for h in domain.trace(domain.normalize(domain.SCENARIOS[0]["inp"]))]
    assert statuses == ["ok", "ok", "stalled", "not reached", "not reached"]


def test_command_that_may_have_run_is_never_resent():
    for sc in domain.SCENARIOS:
        inp = domain.normalize(sc["inp"])
        if domain.diagnose(inp) in domain.MAY_HAVE_EXECUTED:
            assert domain.rule_proposal(inp)["action"] == "page_oncall"
            res = kit.judge(inp, {"action": "resend_command", "page": "yes", "notice": "yes"})
            assert res["verdict"] == "blocked"


def test_fix_that_lands_in_time_pages_nobody():
    assert domain.rule_proposal(domain.normalize(domain.SCENARIOS[0]["inp"])) == {"action": "failover_cellular", "page": "no", "notice": "no"}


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
