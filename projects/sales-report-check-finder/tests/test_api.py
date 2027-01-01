from fastapi.testclient import TestClient

from salescheck.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "What would have caught it" in client.get("/").text


def test_one_visitors_choice_does_not_reach_the_next():
    first = client.post("/api/run", json={}).json()
    dropped = client.post("/api/run", json={"keep": []}).json()
    assert dropped["report"]["after_cents"] != first["report"]["after_cents"]
    assert client.post("/api/run", json={}).json() == first


def test_only_known_checks_are_accepted():
    assert client.post("/api/run", json={"keep": ["drop table"]}).status_code == 422
    assert client.post("/api/run", json={"keep": ["repeat"] * 50}).status_code == 422
