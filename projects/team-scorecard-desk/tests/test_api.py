from fastapi.testclient import TestClient

from scorecard_desk import llm
from scorecard_desk.api import app

c = TestClient(app)


def test_pages_and_health():
    assert c.get("/health").json()["status"] == "ok"
    assert "team-scorecard-desk" in c.get("/").text
    assert len(c.get("/api/team").json()["services"]) == 6
    assert "defect" not in c.get("/api/changes").json()[0]


def test_review_without_gateway_is_labelled(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    r = c.post("/api/changes/PR-421/review", json={}).json()
    assert r["gate"] == "SEND_BACK" and not r["model"]["ran"]
    assert "unavailable" in r["model"]["note"]
    assert c.post("/api/changes/PR-412/review", json={}).json()["gate"] == "HUMAN_REVIEW"


def test_review_adds_model_finding(monkeypatch):
    reply = '{"findings":[{"line":4,"why":"retry can charge twice"}]}'
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (reply, "fallback", "stub"))
    r = c.post("/api/changes/PR-412/review", json={}).json()
    assert r["gate"] == "HUMAN_REVIEW" and r["findings"][0]["by"] == "model"


def test_override_needs_reason():
    url = "/api/changes/PR-421/decide"
    assert c.post(url, json={"decision": "approve"}).status_code == 409
    ok = c.post(url, json={"decision": "approve", "reason": "hotfix, follow-up filed"}).json()
    assert ok["override"]
    assert c.get("/api/audit").json()[0]["pr"] == "PR-421"


def test_bad_note_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("All 500 weeks fits.", "fallback", "stub"))
    r = c.post("/api/plan", json={"selected": ["F1"], "model": True}).json()
    assert r["source"] == "rules" and r["rejected"]
    assert c.post("/api/plan", json={"selected": ["Z"]}).status_code == 422
