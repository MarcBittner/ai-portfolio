from fastapi.testclient import TestClient

from rationalization_desk import llm
from rationalization_desk.api import app

c = TestClient(app)


def test_pages_and_health():
    assert c.get("/health").json()["status"] == "ok"
    assert "platform-rationalization-desk" in c.get("/").text
    d = c.get("/api/portfolio").json()
    assert len(d["platforms"]) == 9 and d["meeting"] < 9


def test_plan_without_gateway_is_labelled(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    r = c.post("/api/plan", json={"retire": ["CRM-B"], "model": True}).json()
    assert r["source"] == "rules" and "unavailable" in r["status"]


def test_unknown_platform_rejected():
    assert c.post("/api/plan", json={"retire": ["NOPE"]}).status_code == 422


def test_model_note_checked(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("Saves 9999k.", "fallback", "stub"))
    r = c.post("/api/plan", json={"retire": ["CRM-B"], "model": True}).json()
    assert r["source"] == "rules" and r["rejected"]


def test_model_note_accepted(monkeypatch):
    from rationalization_desk import plan
    text = plan.rules_note(plan.evaluate(["CRM-B"]))
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (text, "fallback", "stub"))
    r = c.post("/api/plan", json={"retire": ["CRM-B"], "model": True}).json()
    assert r["source"] == "model"
