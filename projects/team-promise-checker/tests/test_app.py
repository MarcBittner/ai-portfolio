from fastapi.testclient import TestClient

from promisecheck.main import app


def test_health_and_nothing_accepts_a_plan():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/api/plan", json={}).status_code in (404, 405)
