from fastapi.testclient import TestClient

from fixagent.api import app

client = TestClient(app)


def test_guided_path():
    assert client.get("/health").json()["ok"]
    assert "Test-first fix agent" in client.get("/").text
    assert len(client.get("/api/cases").json()) == 5
    run = client.post("/api/run", json={"case": "quorum", "use_model": False}).json()
    assert run["status"] == "awaiting_approval"
    assert client.post(f"/api/runs/{run['run_id']}/approve", json={"approver": "priya"}).json()["ok"]
    bad = client.post("/api/bad-patch", json={"case": "quorum", "kind": "exfiltrate"}).json()
    assert not bad["ok"] and "Import" in bad["checks"][0]["detail"]
    assert client.get("/api/eval").json()["passed"]
    assert client.get("/api/impact").json()["runs"] >= 1
    assert client.get("/api/audit").json()["chain_ok"]


def test_unknown_ids_are_404():
    assert client.post("/api/run", json={"case": "nope"}).status_code == 404
    assert client.post("/api/runs/zzz/approve", json={"approver": "a"}).status_code == 404
