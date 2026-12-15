"""Runs against a real Temporal dev server (started by the app lifespan; the CLI is downloaded on first use)."""

import time

import pytest
from fastapi.testclient import TestClient

from auction_ops.api import app, board, drills, engine


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as client:
        assert engine.ready, engine.error
        yield client


@pytest.fixture(autouse=True)
def fresh(c):
    if engine.worker is None:
        c.post("/api/worker/start")
    board.reset()
    drills.clear()


def wait_for(c, drill_id, pred, timeout=60):
    end = time.time() + timeout
    d = None
    while time.time() < end:
        d = c.get(f"/api/drills/{drill_id}").json()
        if pred(d):
            return d
        time.sleep(0.25)
    raise AssertionError(f"timed out; last status {d and d['status']}, progress {d and d['progress']}")


def plan(c, scenario, mode="agent"):
    return c.post("/api/drills", json={"scenario": scenario, "mode": mode}).json()


def approve(c, drill_id, ok=True):
    r = c.post(f"/api/drills/{drill_id}/approval", json={"approver": "ops-lead", "approve": ok})
    assert r.status_code == 200, r.text


def test_health_reports_temporal_up(c):
    assert c.get("/health").json()["temporal"] == "up"


def test_failover_runs_to_the_approval_gate_then_completes(c):
    d = plan(c, "site-outage")
    assert c.post(f"/api/drills/{d['id']}/start", json={}).status_code == 200
    d = wait_for(c, d["id"], lambda x: x["status"] == "awaiting_approval")
    states = {t["step"]: t["state"] for t in d["progress"]["timeline"]}
    assert states["quiesce_at_cycle_boundary"] == "done" and states["smoke_test"] == "done"
    assert states["cutover_dns"] == "awaiting_approval" and states["resume_auctions"] == "pending"
    assert board.paused and board.node != "aws-us-west-2-standby"

    approve(c, d["id"])
    d = wait_for(c, d["id"], lambda x: x["status"] == "completed")
    m = d["evidence"]["measured"]
    assert m["rto_s"] == 20 + 5 + 60 + 45 + 60 + 15 and m["rto_pass"]
    assert m["data_loss_s"] == 2 and m["data_loss_cycles"] == 1 and m["loss_pass"]
    assert d["progress"]["activity_starts"] == len(d["progress"]["completed_steps"])
    b = c.get("/api/board").json()
    assert b["node"] == "aws-us-west-2-standby" and not b["paused"] and b["state"] == "HEALTHY"


def test_rejecting_the_cutover_keeps_traffic_on_prem(c):
    d = plan(c, "site-outage")
    c.post(f"/api/drills/{d['id']}/start", json={})
    wait_for(c, d["id"], lambda x: x["status"] == "awaiting_approval")
    approve(c, d["id"], ok=False)
    d = wait_for(c, d["id"], lambda x: x["status"] == "rejected")
    assert "promote_cloud_standby" in d["progress"]["completed_steps"]
    assert "cutover_dns" not in d["progress"]["completed_steps"]
    assert c.get("/api/board").json()["node"] == "onprem-nj-1"


def test_killed_worker_resumes_from_the_last_completed_step(c):
    d = plan(c, "worker-crash")
    assert d["crash_at"] == "promote_cloud_standby"
    c.post(f"/api/drills/{d['id']}/start", json={})
    d = wait_for(c, d["id"], lambda x: x["status"] == "stalled_no_worker"
                 and "promote_cloud_standby" in x["progress"]["completed_steps"])
    assert d["worker"]["state"] in ("stopped", "stopping")
    done = list(d["progress"]["completed_steps"])
    assert "smoke_test" not in done

    assert c.post("/api/worker/start").json()["started"] is True
    d = wait_for(c, d["id"], lambda x: x["status"] == "awaiting_approval")
    approve(c, d["id"])
    d = wait_for(c, d["id"], lambda x: x["status"] == "completed")
    steps = {s["step"]: s for s in d["progress"]["result"]["steps"]}
    assert steps["promote_cloud_standby"]["worker"] == "worker-1" and steps["promote_cloud_standby"]["attempt"] == 1
    assert steps["smoke_test"]["worker"] == "worker-2"
    promotes = [e for e in d["progress"]["ledger"] if e["step"] == "promote_cloud_standby"]
    assert len(promotes) == 1
    assert d["progress"]["activity_starts"] == len(d["gate"]["final"])


def test_worker_killed_while_waiting_for_approval(c):
    d = plan(c, "site-outage")
    c.post(f"/api/drills/{d['id']}/start", json={})
    wait_for(c, d["id"], lambda x: x["status"] == "awaiting_approval")
    assert c.post("/api/worker/kill").json()["killed"] is True
    approve(c, d["id"])
    d = wait_for(c, d["id"], lambda x: x["status"] == "stalled_no_worker")
    assert "cutover_dns" not in d["progress"]["completed_steps"]
    c.post("/api/worker/start")
    wait_for(c, d["id"], lambda x: x["status"] == "completed")


def test_gate_bypass_is_refused_by_the_activity_itself(c):
    d = plan(c, "replica-lag-40s", mode="reckless")
    assert d["status"] == "held"
    r = c.post(f"/api/drills/{d['id']}/start", json={"bypass_gate": True})
    assert r.status_code == 200
    d = wait_for(c, d["id"], lambda x: x["status"] == "halted")
    res = d["progress"]["result"]
    assert res["failed_step"] == "promote_cloud_standby" and "40s" in res["reason"]
    assert d["progress"]["completed_steps"] == []
    assert not d["evidence"]["measured"]
    assert c.get("/api/board").json()["node"] == "onprem-nj-1"


def test_rollback_plan_has_no_cutover_to_approve(c):
    d = plan(c, "bad-release")
    assert d["gate"]["final"] == ["rollback_release", "smoke_test"]
    assert c.get("/api/board").json()["state"] == "DEGRADED"
    c.post(f"/api/drills/{d['id']}/start", json={})
    wait_for(c, d["id"], lambda x: x["status"] == "completed")
    assert c.get("/api/board").json()["state"] == "HEALTHY"
    r = c.post(f"/api/drills/{d['id']}/approval", json={"approver": "ops-lead", "approve": True})
    assert r.status_code == 409


def test_reset_clears_drills_and_restores_the_seeded_board(c):
    d = plan(c, "site-outage")
    c.post("/api/board/tick")
    assert c.post("/api/reset").json()["cycles"] == 420
    assert c.get(f"/api/drills/{d['id']}").status_code == 404
    assert engine.worker_state == "running" and engine.generation == 1
