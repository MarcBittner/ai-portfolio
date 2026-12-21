from fastapi.testclient import TestClient

from awslab import llm
from awslab.api import app

c = TestClient(app)


def test_pages_and_health():
    assert c.get("/health").json()["status"] == "ok"
    assert "aws-llm-workflow-prototype-lab" in c.get("/").text
    assert len(c.get("/api/stages").json()["stages"]) == 5


def test_bad_mode_rejected():
    assert c.post("/api/run", json={"mode": "x"}).status_code == 422


def test_without_gateway_briefing_is_labelled(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    r = c.post("/api/run", json={"mode": "production", "model": True}).json()
    assert r["brief"]["source"] == "rules" and "unavailable" in r["brief"]["status"]


def test_model_text_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("Only 9999 need action.", "fallback", "stub"))
    r = c.post("/api/run", json={"mode": "production", "model": True}).json()
    assert r["brief"]["source"] == "rules" and r["brief"]["rejected"]


def test_model_text_checked_and_accepted(monkeypatch):
    res = c.post("/api/run", json={"mode": "production"}).json()
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (llm.rules_brief(res), "fallback", "stub"))
    r = c.post("/api/run", json={"mode": "production", "model": True}).json()
    assert r["brief"]["source"] == "model"
