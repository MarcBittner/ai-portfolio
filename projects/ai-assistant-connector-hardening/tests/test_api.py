import pytest
from fastapi.testclient import TestClient

from intake.api import app


@pytest.fixture
def c(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(app, headers={"x-session": "t1"})


def test_health_and_page(c):
    assert c.get("/health").json()["ok"]
    assert "ai-assistant-connector-hardening" in c.get("/").text


def test_review_plan_approval(c):
    c.post("/api/reset")
    r = c.post("/api/requests/meetnotes/review", json={"model": True}).json()
    assert r["review"]["decision"] == "approve_with_conditions"
    assert r["pick_meta"]["tier"] == "offline"
    assert r["review"]["scopes"]["rows"][2]["narrower"] == "calendar.events.readonly"
    n = c.post("/api/requests/meetnotes/note").json()
    assert n["tier"] == "offline" and "approve with conditions" in n["text"]
    assert c.post("/api/requests/meetnotes/propose").status_code == 200
    assert c.post("/api/requests/meetnotes/decide", json={"approver": "priya"}).status_code == 403
    assert c.post("/api/requests/meetnotes/decide", json={"approver": "sec"}).json()["state"] == "applied"
    assert c.get("/api/evidence.json").json()["audit_entries"] == 3


def test_reject_has_no_plan(c):
    c.post("/api/reset")
    c.post("/api/requests/slidesmith/review", json={"model": False})
    assert c.post("/api/requests/slidesmith/propose").status_code == 409


def test_custom_request(c):
    c.post("/api/reset")
    r = c.post("/api/custom", json={"tool": "X", "doc": "We train on your data.", "scopes": ["openid"]}).json()
    out = c.post(f"/api/requests/{r['id']}/review", json={"model": False}).json()
    assert out["review"]["decision"] == "reject"


def test_unknown_request(c):
    assert c.post("/api/requests/nope/review", json={}).status_code == 404


def test_eval_endpoint(c):
    assert c.get("/api/eval").json()["passed"]
