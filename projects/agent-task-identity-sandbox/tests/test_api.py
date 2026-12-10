from fastapi.testclient import TestClient

from task_sandbox.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "One identity per agent task" in client.get("/").text


def test_run_reuse_and_audit():
    run = client.post("/api/runs", json={"agent": "careful"}).json()
    assert run["verdict"] == "accepted"
    assert run["trail"][0]["kind"] == "identity.issued"
    assert client.post(f"/api/runs/{run['id']}/reuse").json()["allowed"] is False
    assert client.get("/api/audit").json()["ok"]
    assert client.post("/api/audit/tamper-check").json()["detected"]


def test_unknown_inputs():
    assert client.post("/api/runs", json={"agent": "nope"}).status_code == 422
    assert client.post("/api/runs/nope/reuse").status_code == 404
