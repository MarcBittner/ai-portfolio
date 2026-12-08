from fastapi.testclient import TestClient

from gfnm import llm
from gfnm.api import app

client = TestClient(app)


def _fake(text, tier="free"):
    return lambda *a, **k: llm.Reply(text, tier, "model-x")


def test_health_and_page():
    assert client.get("/health").json()["ok"] is True
    assert "gpu-fabric-network-monitor" in client.get("/").text
    assert len(client.get("/api/incidents").json()) == 6


def test_incident_payload_has_topology_and_no_truth():
    d = client.get("/api/incidents/miswired-cable").json()
    assert d["topology"]["diff"][0]["type"] == "moved"
    assert "truth" not in d and "truth_lost_gpu_hours" not in d
    assert all("clean" not in s for s in d["tags"].values())


def test_investigate_and_evidence_links():
    r = client.post("/api/investigate", json={"incident": "optic-degradation"}).json()
    assert r["conclusion"]["cause"] == "optic_degradation" and r["summary"]["source"].startswith("offline rules")
    for e in r["conclusion"]["evidence"]:
        assert client.get("/api/evidence", params={"incident": "optic-degradation", "id": e}).status_code == 200
    assert client.get("/api/evidence", params={"incident": "optic-degradation", "id": "ev:99"}).status_code == 404
    assert client.post("/api/investigate", json={"incident": "nope"}).status_code == 404
    assert client.post("/api/investigate", json={"incident": "optic-degradation", "seed": 500}).status_code == 404


def test_mutating_action_needs_approval_over_http():
    h = {"x-session": "api-test"}
    body = {"incident": "optic-degradation", "action": "optic-degradation:drain_link"}
    assert client.post("/api/actions/propose", json=body, headers=h).json()["status"] == "proposed"
    assert client.post("/api/actions/execute", json={"action": body["action"], "approve": True}, headers=h).status_code == 409
    d = client.post("/api/actions/decide", json={"action": body["action"], "approve": True}, headers=h)
    assert d.json()["status"] == "executed (simulated)"
    st = client.get("/api/actions/state", headers=h).json()
    assert st["chain_ok"] and len(st["audit"]) == 4
    assert client.get("/api/actions/state", headers={"x-session": "other"}).json()["audit"] == []


def test_readonly_and_unknown_actions_rejected():
    h = {"x-session": "api-test2"}
    assert client.post("/api/actions/propose", headers=h,
                       json={"incident": "optic-degradation", "action": "optic-degradation:collect_dom"}).status_code == 400
    assert client.post("/api/actions/decide", headers=h, json={"action": "x", "approve": True}).status_code == 404


def test_model_summary_accepted_only_when_grounded(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake("LF-2~SP-1 is losing optic power; drain it."))
    r = client.post("/api/investigate", json={"incident": "optic-degradation", "use_llm": True}).json()
    assert r["summary"]["source"] == "model-x"
    monkeypatch.setattr(llm, "chat", _fake("LF-2~SP-1 lost 999 GPU-hours."))
    r = client.post("/api/investigate", json={"incident": "optic-degradation", "use_llm": True}).json()
    assert "rejected by the validator" in r["summary"]["source"] and "999" not in r["summary"]["text"]
    monkeypatch.setattr(llm, "chat", _fake("The fabric is fine."))
    r = client.post("/api/investigate", json={"incident": "optic-degradation", "use_llm": True}).json()
    assert "rejected" in r["summary"]["source"]


def test_fallback_tier_is_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("LF-2~SP-1 has a failing optic.", "fallback", ""))
    r = client.post("/api/investigate", json={"incident": "optic-degradation", "use_llm": True}).json()
    assert r["summary"]["source"] == "small fallback model"


def test_limit_and_no_answer_fall_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def limit(*a, **k):
        raise llm.LimitReached
    monkeypatch.setattr(llm, "chat", limit)
    r = client.post("/api/investigate", json={"incident": "optic-degradation", "use_llm": True}).json()
    assert "is busy" in r["summary"]["source"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: None)
    r = client.post("/api/investigate", json={"incident": "optic-degradation", "use_llm": True}).json()
    assert r["summary"]["source"] == "offline rules (the shared model did not answer in time)"


def test_ask_runbook_offline_and_validated(monkeypatch):
    r = client.post("/api/ask", json={"question": "how is fabric reliability measured"}).json()
    assert r["sections"][0]["id"] == "FAB-GEN/2.1" and r["source"].startswith("offline rules")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake("It is lost GPU-hours over available GPU-hours [FAB-GEN/2.1]."))
    r = client.post("/api/ask", json={"question": "how is fabric reliability measured", "use_llm": True}).json()
    assert r["source"] == "model-x"
    monkeypatch.setattr(llm, "chat", _fake("Made up [FAB-ZZZ/9.9]."))
    r = client.post("/api/ask", json={"question": "how is fabric reliability measured", "use_llm": True}).json()
    assert "rejected" in r["source"]
    assert client.post("/api/ask", json={"question": "xx"}).status_code == 422


def test_eval_gate_passes_offline():
    r = client.get("/api/eval").json()
    assert r["pass"] and r["cases"] == 48 and r["accuracy"] >= 0.9
    assert r["stress"]["confident_wrong"] == 0
    assert client.get("/api/runbook/FAB-FW/4.1").status_code == 200
    assert client.get("/api/runbook/FAB-FW/9.9").status_code == 404
