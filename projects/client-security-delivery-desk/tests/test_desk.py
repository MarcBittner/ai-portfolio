from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from secdesk import report, rules
from secdesk.api import app
from secdesk.data import seed

TODAY = date(2026, 3, 2)


def finding(state, ident):
    return next(f for f in state["findings"] if f["id"] == ident)


def test_week_lists_late_unowned_and_overdue_incident():
    text = [e["text"] for e in rules.escalations(seed(TODAY), TODAY)]
    assert any("RB-101" in t and "no owner" in t and "past due" in t for t in text)
    assert any("INC-12" in t for t in text)
    assert not any("LS-303" in t for t in text)


def test_closing_needs_evidence_and_a_second_person():
    f = finding(seed(TODAY), "RB-102")
    with pytest.raises(rules.Refused):
        rules.validate(f, "Lena Park", "ok")
    with pytest.raises(rules.Refused):
        rules.validate(f, "Sam Ortiz", "All 14 accounts now prompt for a code")
    rules.validate(f, "Lena Park", "All 14 accounts now prompt for a code")
    assert f["status"] == "Closed"


def test_exception_must_end():
    f = finding(seed(TODAY), "RB-103")
    with pytest.raises(rules.Refused):
        rules.accept_risk(f, "Dean", (TODAY + timedelta(days=900)).isoformat(), "Replacement planned", TODAY)
    rules.accept_risk(f, "Dean", (TODAY + timedelta(days=60)).isoformat(), "Replacement planned", TODAY)
    assert rules.overdue_days(f, TODAY + timedelta(days=50)) == 0


def test_request_reports_scope_and_funding_gaps():
    result = rules.check_request(seed(TODAY), "riverbend", "Penetration testing oversight", 40)
    assert [g.split(":")[0] for g in result["gaps"]] == ["Scope gap", "Funding gap"]
    assert rules.check_request(seed(TODAY), "northfield", "Risk assessment", 12)["ok"]


def test_model_summary_is_checked():
    state = seed(TODAY)
    good = "RB-101 and RB-102 need attention this month."
    assert report.draft(state, "riverbend", TODAY, chat=lambda *a: (good, "m"))["source"] == "m"
    for bad in ("RB-101 is open.", "RB-101 and RB-102 put 900 records at risk.",
                "RB-101 and RB-102 need work. Nothing is past due."):
        out = report.draft(state, "riverbend", TODAY, chat=lambda *a, bad=bad: (bad, "m"))
        assert out["source"] == "Standard wording (no model)"


def test_api_flow():
    c = TestClient(app)
    c.post("/api/reset")
    assert c.get("/health").status_code == 200
    assert "Escalate this week" in c.get("/").text
    assert c.post("/api/findings/RB-101/assign", json={"owner": "Sam Ortiz"}).status_code == 200
    assert c.post("/api/findings/RB-102/validate", json={"who": "Lena Park"}).status_code == 409
    work = {"institution": "northfield", "service": "Risk assessment", "hours": 12, "commit": True}
    assert c.post("/api/requests", json=work).status_code == 200
    assert c.post("/api/requests", json={**work, "hours": 400}).status_code == 409
    assert "RB-101" in c.post("/api/report/riverbend").json()["text"]
