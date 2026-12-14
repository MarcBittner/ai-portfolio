from fastapi.testclient import TestClient

from p2p_desk import llm
from p2p_desk.api import app

c = TestClient(app)


def test_pages_and_health():
    assert c.get("/health").json()["status"] == "ok"
    assert "prototype-to-production-desk" in c.get("/").text
    d = c.get("/api/prototypes").json()
    assert len(d["prototypes"]) == 7 and d["ready"] == 2
    assert c.get("/api/datasets").json()["certified"] == 4


def test_plan_without_gateway_is_labelled(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    r = c.post("/api/plan", json={"promote": ["P1"], "model": True}).json()
    assert r["source"] == "rules" and "unavailable" in r["status"]


def test_unknown_platform_rejected():
    assert c.post("/api/plan", json={"promote": ["NOPE"]}).status_code == 422


def test_model_note_checked(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("Saves 9999 hours.", "fallback", "stub"))
    r = c.post("/api/plan", json={"promote": ["P1"], "model": True}).json()
    assert r["source"] == "rules" and r["rejected"]


def test_model_note_accepted(monkeypatch):
    from p2p_desk import plan
    text = plan.rules_note(plan.evaluate(["P1"]))
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (text, "fallback", "stub"))
    r = c.post("/api/plan", json={"promote": ["P1"], "model": True}).json()
    assert r["source"] == "model"
