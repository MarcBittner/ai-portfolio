import pytest
from fastapi.testclient import TestClient

from credit_alerts.api import app

c = TestClient(app)


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def h(s):
    return {"x-session": s}


def test_health_and_index():
    assert c.get("/health").json()["ok"]
    assert "credit-alert-posting-desk" in c.get("/").text


def test_run_notice_brief_offline():
    v = c.post("/api/run", json={"mode": "keyed"}, headers=h("t1")).json()
    assert v["report"]["ok"] and len(v["alerts"]) == 8
    n = c.post("/api/notice", json={"alert_id": v["alerts"][0]["alert_id"]}, headers=h("t1")).json()
    assert n["tier"] == "offline" and "Northwind" in n["text"]
    b = c.post("/api/brief", headers=h("t1")).json()
    assert "Every check passed" in b["text"]


def test_crash_resume_flow_and_session_isolation():
    v = c.post("/api/run", json={"mode": "naive", "crash": True}, headers=h("t2")).json()
    assert v["crashed"] and c.post("/api/replay", headers=h("t2")).status_code == 409
    assert c.post("/api/resume", headers=h("t3")).status_code == 409
    r = c.post("/api/resume", headers=h("t2")).json()
    assert not r["report"]["ok"] and r["report"]["alerts"] == 9
    b = c.post("/api/brief", headers=h("t2")).json()
    assert "Failed checks" in b["text"]


def test_errors():
    assert c.post("/api/run", json={"mode": "x"}).status_code == 400
    assert c.post("/api/notice", json={"alert_id": "nope"}, headers=h("t4")).status_code == 404
    assert c.post("/api/brief", headers=h("t5")).status_code == 409
    assert c.get("/api/eval").json()["gate"] is True
