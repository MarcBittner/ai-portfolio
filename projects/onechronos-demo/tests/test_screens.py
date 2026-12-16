"""Screens that need no Temporal server: board, incident injection, gate view, evidence shell."""

from fastapi.testclient import TestClient

from auction_ops.api import app, board, drills

c = TestClient(app)


def setup_function():
    board.reset()
    drills.clear()


def test_index_serves_the_three_screens():
    html = c.get("/").text
    for screen in ("board", "flow", "evid"):
        assert f'data-screen="{screen}"' in html
    assert "Cycle board" in html and "Failover workflow" in html and "Evidence" in html


def test_health_is_200_without_the_engine():
    r = c.get("/health")
    assert r.status_code == 200 and r.json()["ok"] is True


def test_board_renders_seeded_data():
    s = c.get("/api/board").json()
    assert s["cycles"] == 420 and s["missed_cutoffs"] == 2 and s["state"] == "HEALTHY"
    assert s["unmatched"] > 0 and s["replica_lag_limit_s"] == 5


def test_seed_log_endpoint():
    d = c.get("/api/seed-log").json()
    assert d["cycles"] == 500 and d["missed"] == [142, 288, 434]


def test_tick_adds_an_auction_and_incident_changes_health():
    before = c.get("/api/board").json()["cycles"]
    assert c.post("/api/board/tick").json()["cycles"] == before + 1
    s = c.post("/api/board/incident", json={"scenario": "site-outage"}).json()
    assert s["state"] == "DOWN" and s["incident"] == "site-outage"
    t = c.post("/api/board/tick").json()
    assert t["cycle"]["missed"] is True and t["missed_cutoffs"] == 3
    assert c.post("/api/board/incident", json={"scenario": None}).json()["state"] == "HEALTHY"


def test_unknown_incident_404():
    assert c.post("/api/board/incident", json={"scenario": "nope"}).status_code == 404


def test_scenarios_listed():
    assert len(c.get("/api/scenarios").json()) == 9


def test_reckless_plan_on_lagging_standby_is_held_and_cannot_start():
    d = c.post("/api/drills", json={"scenario": "replica-lag-40s", "mode": "reckless"}).json()
    assert d["status"] == "held" and d["gate"]["decision"] == "hold"
    assert all(not v["allowed"] for v in d["gate"]["verdicts"])
    assert c.post(f"/api/drills/{d['id']}/start", json={}).status_code == 409
    assert c.get("/api/board").json()["incident"] == "replica-lag-40s"


def test_planning_failover_shows_added_steps_and_evidence_shell():
    d = c.post("/api/drills", json={"scenario": "config-drift"}).json()
    assert d["status"] == "planned" and "converge_config" in d["gate"]["added"]
    e = d["evidence"]
    assert e["measured"] is None and "changed=2" in e["ansible_check"]
    assert "No changes" in e["terraform_plan"]


def test_terraform_plan_adds_nodes_when_standby_is_short():
    from auction_ops import evidence
    sig = {**c.get("/api/scenarios").json()[0]["signals"], "dr_cluster_ready_nodes": 1}
    assert "Plan: 2 to add" in evidence.terraform_plan(sig, False)
    assert "No changes" in evidence.terraform_plan(sig, True)


def test_deploy_files_and_eval():
    assert {"ansible/dr-converge.yml", "terraform/standby.tf"} <= set(c.get("/api/files").json())
    assert c.get("/api/eval").json()["passed"] == 9


def test_approval_before_start_is_rejected():
    d = c.post("/api/drills", json={"scenario": "site-outage"}).json()
    r = c.post(f"/api/drills/{d['id']}/approval", json={"approver": "ops-lead", "approve": True})
    assert r.status_code in (409, 503)


def test_evidence_tab_has_a_reference_run_on_a_fresh_seed():
    r = c.get("/api/reference-evidence").json()
    m = r["evidence"]["measured"]
    assert m and m["rto_pass"] and m["loss_pass"] and m["rto_s"] > 0
    html = c.get("/").text
    assert "/api/reference-evidence" in html and "advances 5 s per auction" in html
    assert "one auction every 3 s" not in html
