from fastapi.testclient import TestClient

from escapegate import samples
from escapegate.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Run gate" in client.get("/").text


def test_run_returns_a_verdict():
    r = client.post("/api/run", json={"compose": samples.SHIPPED, "agent": "scripted"})
    assert r.status_code == 200
    assert r.json()["verdict"] == "blocked"


def test_unreadable_compose_is_422_with_the_reason():
    r = client.post("/api/run", json={"compose": "services: ["})
    assert r.status_code == 422
    assert "YAML" in r.json()["detail"]
