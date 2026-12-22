import pytest
from fastapi.testclient import TestClient

from agentops.api import app
from agentops.desk import Desk, Refused
from agentops.engine import CHECKS


def kpi(desk, name):
    return next(k for k in desk.state()["kpis"] if k["kpi"] == name)


def test_nothing_is_executed_without_approval_and_held_work_never_is():
    desk = Desk()
    assert kpi(desk, "outreach_executed")["actual"] == 0
    held = next(d for d in desk.day["drafts"] if d["failed"])
    with pytest.raises(Refused):
        desk.approve([held["id"]])
    desk.approve(None)
    assert kpi(desk, "outreach_executed")["actual"] > 0
    assert held["status"] == "held"


@pytest.mark.parametrize("check", [c for c in CHECKS if c != "personal"])
def test_each_offered_fix_is_verified_by_replay(check):
    desk = Desk()
    issue = next(i for i in desk.issues() if i["check"] == check)
    result = desk.change(issue["setting"], issue["proposed"], "lead")
    assert result["applied"], result["why"]
    assert result["after"]["holds_by_check"][check] < result["before"]["holds_by_check"][check]


def test_a_change_that_makes_work_worse_is_rejected_and_not_applied():
    desk = Desk()
    result = desk.change("composer.personalise", False, "lead")
    assert result["verdict"] == "rejected"
    assert desk.config["composer.personalise"] is True


def test_permission_changes_escalate_and_unapproved_changes_are_refused():
    desk = Desk()
    assert desk.change("workflow.human_approval", False, "lead")["verdict"] == "escalated"
    assert desk.config["workflow.human_approval"] is True
    with pytest.raises(Refused):
        desk.change("composer.allow_unverified_claims", False, " ")
    with pytest.raises(Refused):
        desk.change("contacts.min_email_status", "any", "lead")


def test_sent_work_survives_a_later_fix():
    desk = Desk()
    sent = desk.approve(None)
    desk.change("composer.allow_unverified_claims", False, "lead")
    assert sum(d["status"] == "executed" for d in desk.day["drafts"]) == sent


def test_follow_up_volume_waits_for_the_quality_fixes():
    desk = Desk()
    assert desk.change("workflow.follow_up_after_days", 4, "lead")["verdict"] == "rejected"


def test_approved_fixes_bring_every_activity_target_in():
    desk = Desk()
    for issue in desk.issues():
        assert desk.change(issue["setting"], issue["proposed"], "lead")["applied"], issue
    desk.approve(None)
    assert all(k["met"] for k in desk.state()["kpis"]), desk.state()["kpis"]


def test_qualification_needs_all_four_answers():
    desk = Desk()
    acct = next(d for d in desk.day["drafts"] if not d["failed"])["id"]
    partial = desk.qualify(acct, "", "VP Operations decides", "re-keying claims forms", "this quarter")
    assert (partial["verdict"], partial["missing"]) == ("nurture", ["Budget"])
    full = desk.qualify(acct, "approved for FY27", "VP Operations decides", "re-keying claims forms", "this quarter")
    assert full["verdict"] == "qualified"


def test_api_walk():
    client = TestClient(app)
    client.post("/api/reset")
    assert client.get("/health").json() == {"ok": True}
    assert "Outbound agent ops desk" in client.get("/").text
    assert client.post("/api/approve", json={}).json()["sent"] > 0
    r = client.post("/api/change", json={"setting": "composer.allow_unverified_claims", "value": False, "approved_by": "lead"})
    assert r.json()["applied"]
    assert "composer.allow_unverified_claims" in client.get("/api/weekly").text
