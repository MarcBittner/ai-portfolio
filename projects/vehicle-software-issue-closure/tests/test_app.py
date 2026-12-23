import pytest
from fastapi.testclient import TestClient

from swquality.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def post(path, body=None):
    return client.post(f"/api/issues/{path}", json=body)


def test_release_is_held_and_older_build_evidence_does_not_count():
    board = client.get("/api/board").json()
    assert board["readiness"]["verdict"] == "Hold"
    assert [h["id"] for h in board["readiness"]["holds"]] == ["PWT-104", "CAL-117"]
    refused = post("PWT-104/close")
    assert refused.status_code == 409
    assert "RUN-311 passed on an older build" in refused.json()["detail"]
    assert "Launch control start" in refused.json()["detail"]


def test_guided_path_reaches_release_with_known_limitations():
    post("PWT-104/runs", {"build": "4.7.0", "setup": "Vehicle", "values": {"gap": 45, "jerk": 10}})
    post("PWT-104/regression", {"name": "Launch control start", "result": "pass"})
    assert post("PWT-104/close").status_code == 200
    board = post("CAL-117/limitation", {"text": "Slow pedal for two minutes below 0 C."}).json()
    assert board["readiness"]["verdict"] == "Release with known limitations"
    assert board["metrics"] == {"open": 2, "oldest_days": 26, "recurring": 0, "supplier_open": 0}


def test_latest_run_outside_limits_blocks_closure():
    post("PWT-104/runs", {"build": "4.7.0", "setup": "Bench", "values": {"gap": 90, "jerk": 9}})
    post("PWT-104/regression", {"name": "Launch control start", "result": "pass"})
    assert "misses the acceptance criteria" in post("PWT-104/close").json()["detail"]


def test_high_severity_cannot_be_accepted_as_limitation():
    assert post("PWT-104/limitation", {"text": "Ship it with the torque gap"}).status_code == 409


def test_run_needs_every_criterion_and_closed_issues_are_fixed():
    assert post("PWT-104/runs", {"build": "4.7.0", "setup": "Bench", "values": {"gap": 1}}).status_code == 422
    assert post("NET-109/close").status_code == 409


def test_pages_serve():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Vehicle software issue closure" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
