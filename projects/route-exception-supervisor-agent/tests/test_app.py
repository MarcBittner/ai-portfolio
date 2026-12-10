import json

import pytest
from fastapi.testclient import TestClient

from routeagent import agent, api, audit, evaluate, llm

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def run(wo, use_model=False):
    return client.post(f"/api/work-orders/{wo}/run", json={"use_model": use_model}).json()


def test_eval_gate_passes():
    report = evaluate.run()
    assert report["ok"], report["rows"]


def test_pages_and_health():
    assert client.get("/health").json()["ok"]
    assert "supervisor" in client.get("/").text.lower()
    assert len(client.get("/api/work-orders").json()["work_orders"]) == 5


def test_nothing_happens_until_a_supervisor_approves():
    r = run("WO-5531")
    assert r["status"] == "awaiting_supervisor" and r["proposal"]["truck"] == "T-07"
    done = client.post(f"/api/runs/{r['run_id']}/decide", json={"approve": True}).json()
    assert done["status"] == "approved" and done["actions"]
    assert client.post(f"/api/runs/{r['run_id']}/decide", json={"approve": True}).status_code == 409


def test_rejection_needs_a_reason():
    r = run("WO-5540")
    url = f"/api/runs/{r['run_id']}/decide"
    assert client.post(url, json={"approve": False}).status_code == 422
    assert client.post(url, json={"approve": False, "reason": "waive it"}).json() == {"status": "rejected", "actions": []}


def test_blocked_plan_cannot_be_approved():
    plan = {"action": "send_back", "credit": 500, "cites": ["SOP-MIS-03"]}
    r = client.post("/api/work-orders/WO-5549/check", json={"proposal": plan}).json()
    assert r["status"] == "blocked"
    assert client.post(f"/api/runs/{r['run_id']}/decide", json={"approve": True}).status_code == 409


def test_planted_note_and_personal_data_never_reach_the_model():
    ctx = agent.run_tools("WO-5549")
    _, user = agent.prompt(ctx, "")
    assert "ignore all previous" not in user.lower() and "$500" not in user
    assert "602-555-0147" not in user and "example.com" not in user
    assert ctx["injection"] and set(ctx["pii"]) >= {"phone", "email"}


def test_finance_document_is_filtered_before_ranking():
    docs, withheld = agent.search("credit write-off limits margin", role="dispatcher")
    assert withheld == 1 and all(d["id"] != "FIN-CRD-09" for d in docs)
    assert agent.search("credit write-off limits margin", role="finance")[0][0]["id"] == "FIN-CRD-09"


def _gateway(monkeypatch, *replies):
    seen = list(replies)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": json.dumps(seen.pop(0)), "tier": "free", "label": "test model"} if seen else None)


GOOD = {"action": "reassign_stops", "truck": "T-07", "cites": ["SOP-BRK-02"], "reason": "T-07 fits"}


def test_model_plan_is_corrected_after_a_rule_rejects_it(monkeypatch):
    _gateway(monkeypatch, {**GOOD, "truck": "T-19"}, GOOD)
    r = agent.run("WO-5531")
    assert r["source"] == "model" and r["model_calls"] == 2 and r["tokens_est"] <= r["token_budget"]


def test_two_bad_model_plans_fall_back_to_rules(monkeypatch):
    _gateway(monkeypatch, {**GOOD, "truck": "T-19"}, {**GOOD, "truck": "T-23"})
    r = agent.run("WO-5531")
    assert r["source"] == "rules" and r["status"] == "awaiting_supervisor" and "broke a rule" in r["note"]


def test_audit_chain_detects_an_edit():
    log = []
    audit.append(log, event="proposed")
    audit.append(log, event="approved")
    assert audit.intact(log)
    log[0]["event"] = "rejected"
    assert not audit.intact(log)
