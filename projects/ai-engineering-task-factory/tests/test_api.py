import time

import pytest
from fastapi.testclient import TestClient

from factory.api import app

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
    assert "ai-engineering-task-factory" in client.get("/").text


def test_catalogue_lists_tickets_and_risky_tools():
    cat = client.get("/api/catalogue").json()
    assert len(cat["tasks"]) == 8
    assert {t["name"] for t in cat["tools"] if t["risky"]} == {"deploy_production", "delete_branch"}


def test_full_run_over_http_and_trace_order():
    rid = client.post("/api/runs", json={"use_llm": False}).json()["id"]
    snap = wait_for(rid, {"awaiting_approval", "done"})
    assert snap["metrics"]["merged"] == 5
    trace = client.get(f"/api/runs/{rid}/trace?task=T1").json()["calls"]
    assert trace[0]["tool"] == "read_file" and trace[0]["stage"] == "implement#1"
    assert {"run_tests", "run_lint", "review_diff", "open_pr", "merge_pr"} <= {c["tool"] for c in trace}


def test_gate_over_http_including_double_approval():
    rid = client.post("/api/runs", json={"tasks": ["T3"], "use_llm": False}).json()["id"]
    snap = wait_for(rid, {"awaiting_approval"})
    assert "deploy_production" not in [e["tool"] for e in snap["effects"]]
    call = next(c for c in snap["calls"] if c["status"] == "awaiting")
    ok = client.post(f"/api/runs/{rid}/decide", json={"call_id": call["id"], "approve": True})
    assert ok.status_code == 200 and ok.json()["tasks"][0]["status"] == "merged"
    assert client.post(f"/api/runs/{rid}/decide", json={"call_id": call["id"], "approve": True}).status_code == 409


def test_crash_and_resume_over_http():
    rid = client.post("/api/runs", json={"tasks": ["T8"], "crash_after": 2, "use_llm": False}).json()["id"]
    wait_for(rid, {"crashed"})
    assert client.post(f"/api/runs/{rid}/resume").status_code == 200
    snap = wait_for(rid, {"done"})
    assert [e["tool"] for e in snap["effects"]] == ["write_patch", "open_pr", "merge_pr"]
    assert client.post(f"/api/runs/{rid}/resume").status_code == 409


def test_events_stream_ends_when_the_run_finishes():
    rid = client.post("/api/runs", json={"tasks": ["T2"], "use_llm": False}).json()["id"]
    with client.stream("GET", f"/api/runs/{rid}/events") as r:
        body = "".join(r.iter_text())
    assert body.count("data: ") >= 1 and '"status": "done"' in body


def test_bad_inputs():
    assert client.post("/api/runs", json={"policy": "nope"}).status_code == 422
    assert client.post("/api/runs", json={"tasks": ["T99"]}).status_code == 422
    assert client.post("/api/runs", json={"crash_after": 0}).status_code == 422
    assert client.get("/api/runs/zzzz").status_code == 404
    assert client.get("/api/eval?policy=x").status_code == 422


def test_eval_gate_passes_strict_and_fails_lax():
    assert client.get("/api/eval?policy=strict").json()["gate_ok"] is True
    lax = client.get("/api/eval?policy=lax").json()
    assert lax["gate_ok"] is False
    failing = {r["behaviour"] for r in lax["rows"] if not r["ok"]}
    assert {"injection_blocked", "risky_action_held_for_approval", "lint_gate",
            "review_gate_catches_weakened_tests"} <= failing
