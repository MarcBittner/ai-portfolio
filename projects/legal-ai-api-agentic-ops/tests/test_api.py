from fastapi.testclient import TestClient

from agentspans.api import app

client = TestClient(app)


def test_page_and_health():
    assert client.get("/health").json()["ok"] is True
    assert "Agent-first operations for a legal AI API" in client.get("/").text


def test_investigate_then_open_a_cited_trace_then_approve():
    d = client.post("/api/investigate/agent-loop?model=false").json()
    assert d["plan"]["status"] == "needs_approval" and not d["model"]["used"]
    t = client.get(f"/api/trace/agent-loop/{d['evidence'][0]['trace_id']}").json()
    assert t["spans"][0]["name"].startswith("invoke_agent")
    r = client.post("/api/runbook/agent-loop/decide", json={"decision": "approve", "name": "Reviewer"}).json()
    assert r["audit"][0]["who"] == "Reviewer"


def test_bad_input_is_refused():
    assert client.get("/api/window/nope").status_code == 404
    assert client.get("/api/sampling/noise?rate=500").status_code == 422
    assert client.post("/api/runbook/noise/decide", json={"decision": "approve", "name": "a"}).status_code == 409
