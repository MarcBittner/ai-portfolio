from fastapi.testclient import TestClient

from agent_telemetry.app import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "Agent telemetry routing desk" in c.get("/").text


def test_run_detail_and_404():
    runs = c.get("/api/runs").json()
    assert len(runs) == 24
    assert c.get(f"/api/runs/{runs[0]['id']}").json()["analysis"]["total_ms"] > 0
    assert c.get("/api/runs/nope").status_code == 404


def test_routing_endpoint():
    p = c.get("/api/routing/presets").json()
    assert c.post("/api/routing", json=p["tuned"]).json()["ok"]
    assert c.post("/api/routing", json=[{"dest": "bad"}]).status_code == 422


def test_cluster_and_boundary():
    assert len(c.get("/api/cluster").json()["firing"]) == 3
    assert sum(not e["ok"] for e in c.get("/api/boundary").json()) == 1
