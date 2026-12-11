from fastapi.testclient import TestClient

from ircmd import gateway
from ircmd.api import app

client = TestClient(app)


def test_guided_path(monkeypatch):
    def down(*a, **k):
        raise RuntimeError("gateway unreachable")

    monkeypatch.setattr(gateway, "chat", down)
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    cid = client.post("/api/case", json={"scenario": "leaked-key"}).json()["id"]
    assert client.post(f"/api/case/{cid}/postmortem").status_code == 409
    first = client.post(f"/api/case/{cid}/step", json={}).json()
    assert first["pick"]["chosen_by"] == "playbook" and "unavailable" in first["pick"]["note"]
    full = client.post(f"/api/case/{cid}/run").json()
    assert full["assessment"]["severity"] == "SEV1" and len(full["assessment"]["injections"]) == 1
    refused = client.post(f"/api/case/{cid}/decide", json={"action": "disable_key", "role": "agent"}).json()
    assert not refused["result"]["ok"]
    ok = client.post(f"/api/case/{cid}/decide", json={"action": "disable_key", "role": "incident_commander"}).json()
    assert ok["result"]["ok"]
    assert client.post(f"/api/case/{cid}/tamper").json()["chain_broken_at"]
    pm = client.post(f"/api/case/{cid}/postmortem").json()
    assert pm["source"] == "code template" and "## Timeline" in pm["markdown"]
    assert client.get("/api/board").json()["worst_region"] == "EU"
    assert client.get("/api/eval").json()["passed"]


def test_unknown_ids():
    assert client.post("/api/case", json={"scenario": "nope"}).status_code == 404
    assert client.post("/api/case/nope/run").status_code == 404
