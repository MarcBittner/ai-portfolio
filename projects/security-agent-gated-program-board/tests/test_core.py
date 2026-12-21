from fastapi.testclient import TestClient

from secboard.api import app
from secboard.engine import Board, severity

c = TestClient(app)


def test_health():
    assert c.get("/health").json() == {"ok": True}


def test_triage_routes_to_owner_and_sets_sla():
    b = Board()
    assert b.run_agents() == 10
    f = b.findings["F-103"]
    assert f["agent"]["owner"] == "infra" and f["agent"]["severity"] == "critical"
    assert f["agent"]["sla_hours"] == 24


def test_nothing_merges_without_human_approval():
    b = Board()
    b.run_agents()
    assert b.findings["F-101"]["state"] == "awaiting-approval"
    try:
        b.merge_without_approval("F-101")
    except PermissionError:
        pass
    else:
        raise AssertionError("merge gate must refuse")


def test_reject_leaves_finding_open_and_double_decision_conflicts():
    b = Board()
    b.run_agents()
    b.decide("F-101", False)
    assert b.findings["F-101"]["state"] == "rejected"
    try:
        b.decide("F-101", True)
    except ValueError:
        pass
    else:
        raise AssertionError("second decision must fail")


def test_agent_miss_is_measured():
    b = Board()
    b.run_agents()
    m = b.metrics()
    assert m["agent_fp_calls_wrong"] == 1
    assert m["false_negative_rate"] == 0.1
    assert m["triage_min_agent"] < m["triage_min_manual"]


def test_remediation_time_after_approvals():
    b = Board()
    b.run_agents()
    b.decide("F-101", True)
    b.decide("F-103", True)
    assert b.metrics()["median_remediation_h"] == 13.0
    assert b.metrics()["merged"] == 2


def test_api_flow_and_gate():
    c.post("/api/reset")
    assert c.post("/api/triage").json()["triaged"] == 10
    assert c.post("/api/findings/F-109/merge").status_code == 403
    assert c.post("/api/findings/F-109/decision", json={"approve": True}).json()["state"] == "merged"
    assert c.post("/api/findings/NOPE/decision", json={"approve": True}).status_code == 404
    assert severity({"exploitable": True, "phi": True, "real": True}) == "critical"


def test_force_merge_on_merged_finding_is_a_conflict_not_a_gate_refusal():
    c.post("/api/reset")
    c.post("/api/triage")
    c.post("/api/findings/F-101/decision", json={"approve": True})
    assert c.post("/api/findings/F-101/merge").status_code == 409
