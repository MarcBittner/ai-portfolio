from fastapi.testclient import TestClient

from lead_desk.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json()["status"] == "ok"
    assert "Every feature" in c.get("/").text


def test_board_replays_moves_and_reports_blocked_move():
    r = c.post("/api/board", json={"moves": [{"kind": "advance", "task": "T4"}]}).json()
    assert r["log"]["ok"] is False
    r = c.post("/api/board", json={"moves": [{"kind": "second_reviewer", "task": "T4"}, {"kind": "advance", "task": "T4"}]}).json()
    assert next(t for t in r["tasks"] if t["id"] == "T4")["stage"] == "qa"


def test_intake_without_gateway_uses_rules_and_says_so():
    r = c.post("/api/intake", json={"text": "payment letter for every user", "model": True}).json()
    assert r["source"] == "rules" and "model not used" in r["model_note"]


def test_brief_rules_only():
    r = c.post("/api/brief", json={"moves": []}).json()
    assert r["source"] == "rules" and "open" in r["headline"]
