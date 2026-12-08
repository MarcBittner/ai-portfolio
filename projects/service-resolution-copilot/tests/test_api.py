import pytest
from fastapi.testclient import TestClient

from copilot.api import app

H = {"x-session": "t1"}


@pytest.fixture
def c(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(app)


def post(c, text, product="", sid="t1"):
    return c.post("/api/tickets", json={"text": text, "product": product}, headers={"x-session": sid}).json()


def test_health_and_index(c):
    assert c.get("/health").json()["ok"]
    assert "Service resolution copilot" in c.get("/").text


def test_empty_ticket_rejected(c):
    assert c.post("/api/tickets", json={"text": "  "}).status_code == 422


def test_agent_cannot_approve_dispatch_but_team_lead_can(c):
    r = post(c, "E34 low pressure, ice on the evaporator", "ChillPro 400", "a")
    body = {"ticket": r["id"], "action": "dispatch_technician", "role": "agent"}
    bad = c.post("/api/decide", json=body, headers={"x-session": "a"})
    assert bad.status_code == 403
    body["role"] = "team lead"
    ok = c.post("/api/decide", json=body, headers={"x-session": "a"})
    assert ok.status_code == 200
    assert any(a["status"].startswith("applied") for a in ok.json()["actions"] if a["kind"] == "dispatch_technician")
    assert c.post("/api/decide", json=body, headers={"x-session": "a"}).status_code == 409


def test_audit_is_hash_chained_and_session_scoped(c):
    post(c, "Our chiller trips on E21", "ChillPro 400", "b")
    a = c.get("/api/audit", headers={"x-session": "b"}).json()
    assert a and a[0]["hash"] and c.get("/api/audit", headers={"x-session": "other"}).json() == []


def test_eval_endpoint(c):
    assert c.get("/api/eval").json()["pass"]
