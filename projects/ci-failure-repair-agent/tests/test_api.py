from fastapi.testclient import TestClient

from cirepair.api import app

client = TestClient(app)


def test_guided_path():
    assert client.get("/health").json()["ok"]
    assert "CI failure repair agent" in client.get("/").text
    jobs = client.get("/api/jobs").json()
    assert "reference" not in jobs[0] and "hidden_tests" not in jobs[0]
    run = client.post("/api/run", json={"job": jobs[0]["id"], "use_model": False}).json()
    assert run["status"] == "awaiting_approval"
    assert client.post(f"/api/runs/{run['run_id']}/approve", json={"approver": "priya"}).json()["ok"]
    assert client.get("/api/log").json()["chain_ok"]
    assert client.get("/api/health-board").json()["repairs_merged"] >= 1


def test_unknown_job_is_404():
    assert client.post("/api/run", json={"job": "nope"}).status_code == 404
