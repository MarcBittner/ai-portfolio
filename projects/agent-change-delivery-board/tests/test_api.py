from fastapi.testclient import TestClient

from delivery_board import llm
from delivery_board.api import app

c = TestClient(app)


def test_pages_and_board():
    assert c.get("/health").json()["status"] == "ok"
    assert "trust the date" in c.get("/").text
    b = c.get("/api/board?reviewers=2").json()
    assert len(b["milestones"]) == 4
    assert c.get("/api/board?reviewers=9").status_code == 422


def test_model_unavailable_falls_back(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    r = c.post("/api/triage", json={"spec": "Change the fee, tests.", "model": True}).json()
    assert r["source"] == "code" and r["result"]["tier"] == 3 and "No model answer" in r["note"]
    n = c.post("/api/note", json={"model": True}).json()
    assert n["source"] == "code"


def test_model_cannot_lower(monkeypatch):
    monkeypatch.setattr(llm, "ask", lambda *a, **k: ({"tier": 1}, "free", "m"))
    r = c.post("/api/triage", json={"spec": "Export client records.", "model": True}).json()
    assert r["result"]["tier"] == 3 and "refused" in r["result"]["outcome"]
