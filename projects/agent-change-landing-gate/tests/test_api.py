from fastapi.testclient import TestClient

from landing_gate.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["ok"] is True
    assert "landing gate" in c.get("/").text.lower()


def test_queue_and_run():
    q = c.get("/api/queue").json()
    assert len(q["changes"]) == 12
    r = c.post("/api/changes/C-04/run", json={}).json()
    assert r["decision"]["lane"] == "AUTO_MERGE" and r["review"]["source"].startswith("offline")
    assert c.post("/api/changes/C-99/run", json={}).status_code == 404


def test_verify_tamper():
    ok = c.post("/api/verify", json={"id": "C-04", "target": "cmd/api"}).json()
    bad = c.post("/api/verify", json={"id": "C-04", "target": "cmd/api", "tamper": True}).json()
    assert ok["verify"]["ok"] and not bad["verify"]["ok"]
    assert c.post("/api/verify", json={"id": "C-06", "target": "cmd/api"}).status_code == 409


def test_eval_dora_traces():
    assert c.get("/api/eval").json()["gate_passes"]
    d = c.post("/api/dora", json={"reviewer_miss": 0.3, "capacity": 4.4}).json()
    assert d["pr_only"]["failures"] >= d["with_gate"]["failures"]
    assert c.get("/api/traces").json()["paid_usd"] == 0.0
