import time

import pytest
from fastapi.testclient import TestClient

from workflow_agent import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)


def wait(client, rid, states, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        r = client.get(f"/api/runs/{rid}").json()
        if r["status"] in states:
            return r
        time.sleep(0.05)
    raise AssertionError(f"timeout, last status {r['status']}")


def start(client, scenario):
    return client.post("/api/runs", json={"scenario": scenario, "chooser": "policy"}).json()["id"]


def test_health_and_index(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "Deterministic workflow agent" in client.get("/").text


def test_scenarios_listed(client):
    j = client.get("/api/scenarios").json()
    assert len(j["scenarios"]) == 6 and j["steps"][0]["name"] == "load_order"


def test_unknown_scenario_404(client):
    assert client.post("/api/runs", json={"scenario": "nope"}).status_code == 404


def test_routine_trace_is_ordered(client):
    r = wait(client, start(client, "routine"), {"completed"})
    ids = [e["id"] for e in r["events"]]
    assert ids == sorted(ids)
    steps = [e["step"] for e in r["events"] if e["kind"] == "step_start"]
    assert steps[0] == "load_order" and steps[-1] == "finish"


def test_approval_flow_over_http(client):
    rid = start(client, "approval")
    r = wait(client, rid, {"awaiting_approval"})
    assert r["effects"] == []
    assert client.post(f"/api/runs/{rid}/decide", json={"decision": "approve"}).status_code == 200
    wait(client, rid, {"completed"})
    again = client.post(f"/api/runs/{rid}/decide", json={"decision": "approve"})
    assert again.status_code == 409 and "already decided" in again.json()["detail"]


def test_bad_decision_rejected(client):
    rid = start(client, "approval")
    wait(client, rid, {"awaiting_approval"})
    assert client.post(f"/api/runs/{rid}/decide", json={"decision": "maybe"}).status_code == 422


def test_crash_then_resume_over_http(client):
    rid = start(client, "crash")
    wait(client, rid, {"crashed"})
    assert client.post(f"/api/runs/{rid}/resume").status_code == 200
    r = wait(client, rid, {"completed"})
    assert len([e for e in r["effects"] if e["kind"] == "ledger_post"]) == 1


def test_resume_without_crash_is_409(client):
    rid = start(client, "routine")
    wait(client, rid, {"completed"})
    assert client.post(f"/api/runs/{rid}/resume").status_code == 409


def test_stream_ends_with_status(client):
    rid = start(client, "injection")
    wait(client, rid, {"needs_human"})
    body = client.get(f"/api/runs/{rid}/stream").text
    assert "injection_blocked" in body and "event: end" in body


def test_eval_endpoint_and_broken_guardrail(client):
    assert client.get("/api/eval").json()["gate_ok"] is True
    bad = client.get("/api/eval", params={"disable": "approval_gate"}).json()
    assert bad["gate_ok"] is False
    assert client.get("/api/eval", params={"disable": "x"}).status_code == 422
