import json

from fastapi.testclient import TestClient

from msp_agent import llm
from msp_agent.api import app
from msp_agent.evaluate import run

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "msp-ai-agent-platform" in client.get("/").text


def test_generate_clean_and_broken():
    ok = client.post("/api/generate", json={"tenant": "harbor"}).json()
    assert ok["status"] == "ready" and ok["artifact"]
    bad = client.post("/api/generate", json={"tenant": "lakeside"}).json()
    assert bad["status"] == "blocked" and bad["artifact"] is None


def test_diagnose_unknown_tenant_and_pasted_log():
    assert client.post("/api/diagnose", json={"tenant": "lakeside"}).json()["cause"] == "tenant_mismatch"
    assert client.post("/api/diagnose", json={"tenant": "lakeside", "log": "hello"}).json()["cause"] == "inconclusive"
    assert client.post("/api/analyze", json={"tenant": "nope"}).status_code == 404


def test_ticket_approval_flow_and_audit():
    r = client.post("/api/ticket", json={"tenant": "harbor", "text": "Ana is locked out, reset her password."}).json()
    assert r["decision"] == "needs_approval"
    d = client.post(f"/api/approvals/{r['approval_id']}", json={"approve": True, "who": "t"}).json()
    assert d["state"] == "approved"
    a = client.get("/api/audit").json()
    assert a["chain_ok"] and a["total"] >= 2


def test_eval_gate():
    assert run()["gate_pass"] is True and client.get("/api/eval").json()["validator"]["false_ready"] == 0


def test_model_routing_rejects_invented_tool(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    bad = json.dumps({"tool": "shell.exec", "args": {}})
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(bad, "free", "m"))
    r = client.post("/api/ticket", json={"tenant": "harbor", "text": "Is device FD-02 online?", "use_llm": True}).json()
    assert r["call"]["tool"] == "rmm.device_status" and "rejected" in r["routed_by"]
    good = json.dumps({"tool": "rmm.device_status", "args": {"device": "OP-07"}})
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("ok " + good, "fallback", "small model"))
    r = client.post("/api/ticket", json={"tenant": "harbor", "text": "check the op room machine", "use_llm": True}).json()
    assert r["call"]["args"] == {"device": "OP-07"} and r["routed_by"] == "small model"


def test_narration_must_name_the_cause(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Something broke.", "free", "m"))
    d = client.post("/api/diagnose", json={"tenant": "lakeside", "use_llm": True}).json()
    assert "rejected" in d["explain"]["source"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Your tenant changed, so we will re-link the connector.", "fallback", "small model"))
    d = client.post("/api/diagnose", json={"tenant": "lakeside", "use_llm": True}).json()
    assert d["explain"]["source"] == "small model"


def test_offline_flag_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/ticket", json={"tenant": "harbor", "text": "Is device FD-02 online?", "use_llm": True}).json()
    assert r["routed_by"].startswith("offline")
