from fastapi.testclient import TestClient

from bidinfra.app import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "miss a bid" in client.get("/").text


def test_change_check_blocks_a_morning_upgrade():
    body = client.post("/api/check-change", json={"change": "eks-upgrade", "start": 540}).json()
    assert body["verdict"] == "block" and body["safe_start"]


def test_sample_plan_round_trip():
    sample = client.get("/api/state").json()["sample_plan"]
    body = client.post("/api/check-plan", json={"plan": sample, "start": 1200}).json()
    assert body["verdict"] == "ship" and len(body["resources"]) == 3


def test_bad_input_is_422():
    assert client.post("/api/check-plan", json={"plan": "[1]", "start": 0}).status_code == 422
    assert client.post("/api/check-plan", json={"plan": "nope", "start": 0}).status_code == 422
    assert client.post("/api/outage", json={"component": "x", "start": 0, "minutes": 30}).status_code == 422
    assert client.get("/api/plan?weeks=99").status_code == 422
