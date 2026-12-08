import json

import pytest
from fastapi.testclient import TestClient

from ftc import llm
from ftc.api import app

client = TestClient(app)


def _fake(text, tier="free"):
    return lambda *a, **k: llm.Reply(text, tier, "model-x")


def test_health_and_page():
    assert client.get("/health").json()["ok"] is True
    assert "facility-telemetry-copilot" in client.get("/").text
    assert len(client.get("/api/incidents").json()) == 6


def test_investigate_and_evidence_links():
    r = client.post("/api/investigate", json={"incident": "cdu-setpoint"}).json()
    assert r["conclusion"]["cause"] == "setpoint_change"
    assert r["summary"]["source"].startswith("offline rules")
    for e in r["conclusion"]["evidence"]:
        assert client.get("/api/evidence", params={"incident": "cdu-setpoint", "id": e}).status_code == 200
    assert client.get("/api/evidence", params={"incident": "cdu-setpoint", "id": "ev:99"}).status_code == 404
    assert client.post("/api/investigate", json={"incident": "nope"}).status_code == 404


def test_mutating_action_needs_approval_over_http():
    h = {"x-session": "api-test"}
    body = {"incident": "cdu-setpoint", "action": "cdu-setpoint:revert_setpoint"}
    assert client.post("/api/actions/propose", json=body, headers=h).json()["status"] == "proposed"
    r = client.post("/api/actions/execute", json={"action": body["action"], "approve": True}, headers=h)
    assert r.status_code == 409
    d = client.post("/api/actions/decide", json={"action": body["action"], "approve": True}, headers=h)
    assert d.json()["status"] == "executed (simulated)"
    st = client.get("/api/actions/state", headers=h).json()
    assert st["chain_ok"] and len(st["audit"]) == 4
    other = client.get("/api/actions/state", headers={"x-session": "someone-else"}).json()
    assert other["audit"] == []


def test_readonly_and_unknown_actions_rejected():
    h = {"x-session": "api-test2"}
    assert client.post("/api/actions/propose", headers=h,
                       json={"incident": "cdu-setpoint", "action": "cdu-setpoint:log_change"}).status_code == 400
    assert client.post("/api/actions/decide", headers=h,
                       json={"action": "x", "approve": True}).status_code == 404


def test_model_summary_accepted_only_when_grounded(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake("CDU-3 lost pressure at 09:20 after a setpoint change; revert it."))
    r = client.post("/api/investigate", json={"incident": "cdu-setpoint", "use_llm": True}).json()
    assert r["summary"]["source"] == "model-x" and "CDU-3" in r["summary"]["text"]
    monkeypatch.setattr(llm, "chat", _fake("CDU-3 lost 999 kPa at 03:33."))
    r = client.post("/api/investigate", json={"incident": "cdu-setpoint", "use_llm": True}).json()
    assert "rejected" in r["summary"]["source"] and r["summary"]["text"] == r["conclusion"]["text"]
    monkeypatch.setattr(llm, "chat", _fake("Something happened at 09:20."))
    r = client.post("/api/investigate", json={"incident": "cdu-setpoint", "use_llm": True}).json()
    assert "rejected" in r["summary"]["source"]


def test_visitor_limit_is_reported_not_a_500(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def limited(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", limited)
    r = client.post("/api/investigate", json={"incident": "cdu-setpoint", "use_llm": True})
    assert r.status_code == 200 and "limit" in r.json()["summary"]["source"]
    r = client.post("/api/ask", json={"question": "generator exhaust test", "use_llm": True})
    assert r.status_code == 200 and "limit" in r.json()["source"]


def test_fallback_tier_is_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("CDU-3 at 09:20: revert.", "fallback", "small CPU model"))
    r = client.post("/api/investigate", json={"incident": "cdu-setpoint", "use_llm": True}).json()
    assert r["summary"]["source"] == "small CPU model"


def test_ask_citations_must_be_retrieved(monkeypatch):
    q = {"question": "why is the CDU differential pressure low after the pump speed was changed"}
    r = client.post("/api/ask", json=q).json()
    assert r["sections"][0]["id"] == "CDU-100/4.1" and r["source"].startswith("offline rules")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake("Revert the pump speed [CDU-100/4.1]."))
    assert client.post("/api/ask", json={**q, "use_llm": True}).json()["answer"].endswith("[CDU-100/4.1].")
    monkeypatch.setattr(llm, "chat", _fake("Do this [UPS-500/9.9]."))
    r = client.post("/api/ask", json={**q, "use_llm": True}).json()
    assert r["answer"].startswith("Best match") and "rejected" in r["source"]


def test_eval_endpoint():
    r = client.get("/api/eval").json()
    assert r["pass"] and json.dumps(r)


@pytest.mark.parametrize("n", [1, 100])
def test_bad_seed_is_404(n):
    assert client.get("/api/incidents/cdu-setpoint", params={"seed": n if n > 50 else -n}).status_code == 404


def test_summary_endpoint_returns_wording_and_source(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake("CDU-3 dropped at 09:20; revert the setpoint."))
    r = client.post("/api/summary", json={"incident": "cdu-setpoint"}).json()
    assert r["source"] == "model-x" and "CDU-3" in r["text"]
