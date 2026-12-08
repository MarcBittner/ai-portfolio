import pytest
from fastapi.testclient import TestClient

from approval_pipeline import api, evals, store


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)


H = {"x-tenant": "tenant-abcdef"}


def wait(client, rid, states):
    import time
    for _ in range(100):
        r = client.get(f"/api/runs/{rid}", headers=H).json()
        if r["status"] in states:
            return r
        time.sleep(0.05)
    raise AssertionError(r["status"])


def test_health_and_page(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "Marketing agent" in client.get("/").text


def test_tenant_header_required(client):
    assert client.get("/api/runs").status_code == 400


def test_risky_flow_over_http(client):
    rid = client.post("/api/runs", json={"scenario": "risky", "live": False}, headers=H).json()["run_id"]
    run = wait(client, rid, {"awaiting_approval"})
    assert [s["tool"] for s in run["steps"]][-1] == "publish_to_cms"
    assert run["steps"][-1]["args"]["slug"] == "water-temperature-for-pour-over"
    aid = client.get("/api/actions", headers=H).json()[0]["id"]
    assert client.get("/api/cms", headers=H).json() == []
    assert client.post(f"/api/actions/{aid}/decide", json={"approve": True}, headers=H).status_code == 200
    assert client.post(f"/api/actions/{aid}/decide", json={"approve": True}, headers=H).status_code == 409
    assert [c["kind"] for c in client.get("/api/cms", headers=H).json()] == ["published"]


def test_other_tenant_sees_nothing(client):
    rid = client.post("/api/runs", json={"scenario": "routine", "live": False}, headers=H).json()["run_id"]
    wait(client, rid, {"complete"})
    other = {"x-tenant": "someone-else-1"}
    assert client.get(f"/api/runs/{rid}", headers=other).status_code == 404
    assert client.get("/api/cms", headers=other).json() == []


def test_crash_scenario_resume_over_http(client):
    rid = client.post("/api/runs", json={"scenario": "crash", "live": False}, headers=H).json()["run_id"]
    wait(client, rid, {"interrupted"})
    assert client.post(f"/api/runs/{rid}/resume", headers=H).status_code == 200
    run = wait(client, rid, {"complete"})
    assert run["final_hash"] and len(client.get("/api/cms", headers=H).json()) == 1
    assert client.post(f"/api/runs/{rid}/resume", headers=H).status_code == 409


def test_events_stream_ends_with_final_snapshot(client):
    rid = client.post("/api/runs", json={"scenario": "injection", "live": False}, headers=H).json()["run_id"]
    body = client.get(f"/api/runs/{rid}/events", headers=H).text
    assert "event: run" in body and body.rstrip().endswith("data: {}")
    assert '"status": "complete"' in body


def test_eval_gate_passes_strict_and_fails_terse(client):
    assert evals.main(["--prompt", "strict"]) == 0
    assert evals.main(["--prompt", "terse"]) == 1
    r = client.post("/api/evals", json={"prompt": "terse"}).json()
    assert r["gate_ok"] is False
    assert {b["behaviour"] for b in r["behaviours"] if not b["ok"]} == {"brand_compliance"}
