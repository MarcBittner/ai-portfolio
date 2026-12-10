from fastapi.testclient import TestClient

from tidd.api import app

c = TestClient(app)


def test_health_page_and_plan():
    assert c.get("/health").json()["status"] == "ok"
    assert "Tenant inference decision desk" in c.get("/").text
    assert c.post("/api/plan", json={}).json()["total"] > 0
    assert c.post("/api/plan", json={"spikes": {"travel": 99}}).status_code == 422


def test_decision_log():
    body = {"session": "abcdef123", "decision": "approved", "decider": "reviewer"}
    assert c.post("/api/proposals/route-small/decision", json=body).json()[0]["number"] == "ADR-001"
    assert c.post("/api/proposals/cpu-doc/decision", json=body).status_code == 422
    assert c.get("/api/proposals/nope/review").status_code == 404
