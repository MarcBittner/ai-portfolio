from fastapi.testclient import TestClient

from support_floor_copilot.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").status_code == 200
    assert "Support floor copilot" in c.get("/").text


def test_state_roundtrip():
    r = c.post("/api/state", json={"scenario": "sick-calls", "tick": 4})
    assert r.status_code == 200
    assert r.json()["pending"][0]["kind"] == "move"


def test_bad_requests_are_refused():
    assert c.post("/api/state", json={"scenario": "nope", "tick": 4}).status_code == 422
    assert c.post("/api/state", json={"scenario": "chat-surge", "tick": 99}).status_code == 422
    assert c.post("/api/state", json={"scenario": "chat-surge", "tick": 4, "decisions": {"x": "maybe"}}).status_code == 422


def test_checks_endpoint():
    assert c.get("/api/checks").json()["passed"] is True
