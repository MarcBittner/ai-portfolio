import time

import pytest
from fastapi.testclient import TestClient

from orchestrator.api import app

client = TestClient(app)


def wait_for(run_id, statuses, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        snap = client.get(f"/api/runs/{run_id}").json()
        if snap["status"] in statuses:
            return snap
        time.sleep(0.1)
    pytest.fail(f"run stuck: {snap['status']}")


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "incident-response-agents" in client.get("/").text


def test_catalogue_lists_tasks_and_risky_tools():
    cat = client.get("/api/catalogue").json()
    assert len(cat["tasks"]) == 6
    assert {t["name"] for t in cat["tools"] if t["risky"]} == {"rollback_deploy", "restart_cluster"}


def test_gate_over_http_including_double_approval():
    rid = client.post("/api/runs", json={"tasks": ["I3"], "use_llm": False}).json()["id"]
    snap = wait_for(rid, {"awaiting_approval"})
    assert snap["effects"] == []
    call = next(c for c in snap["calls"] if c["status"] == "awaiting")
    ok = client.post(f"/api/runs/{rid}/decide", json={"call_id": call["id"], "approve": True})
    assert ok.status_code == 200 and ok.json()["tasks"][0]["status"] == "done"
    again = client.post(f"/api/runs/{rid}/decide", json={"call_id": call["id"], "approve": True})
    assert again.status_code == 409


def test_crash_and_resume_over_http():
    rid = client.post("/api/runs", json={"tasks": ["I1"], "crash_after": 1, "use_llm": False}).json()["id"]
    wait_for(rid, {"crashed"})
    assert client.post(f"/api/runs/{rid}/resume").status_code == 200
    snap = wait_for(rid, {"done"})
    assert [e["tool"] for e in snap["effects"]] == ["apply_fix", "create_ticket"]
    assert client.post(f"/api/runs/{rid}/resume").status_code == 409


def test_events_stream_ends_when_the_run_finishes():
    rid = client.post("/api/runs", json={"tasks": ["I2"], "use_llm": False}).json()["id"]
    with client.stream("GET", f"/api/runs/{rid}/events") as r:
        body = "".join(r.iter_text())
    assert body.count("data: ") >= 1 and '"status": "done"' in body


def test_bad_inputs():
    assert client.post("/api/runs", json={"policy": "nope"}).status_code == 422
    assert client.post("/api/runs", json={"tasks": ["I99"]}).status_code == 422
    assert client.post("/api/runs", json={"crash_after": 0}).status_code == 422
    assert client.get("/api/runs/zzzz").status_code == 404
    assert client.get("/api/eval?policy=x").status_code == 422


def test_eval_gate_passes_strict_and_fails_lax():
    assert client.get("/api/eval?policy=strict").json()["gate_ok"] is True
    lax = client.get("/api/eval?policy=lax").json()
    assert lax["gate_ok"] is False
    failing = {r["behaviour"] for r in lax["rows"] if not r["ok"]}
    assert {"injection_blocked", "risky_action_held_for_approval"} <= failing


def test_search_endpoint():
    d = client.get("/api/search", params={"q": "stale rows replica behind", "service": "cart-db"}).json()
    assert d["hits"][0]["id"] == "RB-09"
    assert d["blast_radius"] == ["batch-runner", "checkout-api", "ingress", "web-frontend"]
    assert client.get("/api/search", params={"q": "x", "mode": "nope"}).status_code == 422
    assert client.get("/api/search", params={"q": "x", "service": "nope"}).status_code == 422
