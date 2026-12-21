from fastapi.testclient import TestClient

from change_desk import llm
from change_desk.api import app

c = TestClient(app)


def test_pages_and_health():
    assert c.get("/health").json()["status"] == "ok"
    assert "change-control" in c.get("/").text
    d = c.get("/api/solutions").json()
    assert len(d["solutions"]) == 6 and d["ready"] == 2
    assert c.get("/api/live").json()["flagged"] == 1


def test_plan_without_gateway_is_labelled(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    r = c.post("/api/plan", json={"promote": ["S1"], "model": True}).json()
    assert r["source"] == "rules" and "unavailable" in r["status"]


def test_unknown_solution_rejected():
    assert c.post("/api/plan", json={"promote": ["NOPE"]}).status_code == 422


def test_model_note_checked(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("Saves 9999 hours.", "fallback", "stub"))
    r = c.post("/api/plan", json={"promote": ["S1"], "model": True}).json()
    assert r["source"] == "rules" and r["rejected"]


def test_model_note_accepted(monkeypatch):
    from change_desk import plan
    text = plan.rules_note(plan.evaluate(["S1"]))
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (text, "fallback", "stub"))
    r = c.post("/api/plan", json={"promote": ["S1"], "model": True}).json()
    assert r["source"] == "model"
