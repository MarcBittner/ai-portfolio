from datetime import date

import pytest

from legalplan.models import AuditEvent, Election, EnrollmentWindow, IntegrationEvent, Member

pytestmark = pytest.mark.django_db


@pytest.fixture
def windows(seeded):
    spans = {"NWL-100": (date(2026, 12, 10), date(2027, 1, 9)), "RVH-200": (date(2026, 11, 25), date(2026, 12, 25)), "HPR-300": (date(2026, 11, 1), date(2026, 12, 17))}
    for code, (opens, closes) in spans.items():
        EnrollmentWindow.objects.filter(employer_group__code=code).update(opens_on=opens, closes_on=closes)


def elect(client, member_id, plan_code, fault="none"):
    return client.post("/api/v1/enrollment/elect", {"member_id": member_id, "plan_code": plan_code, "payroll_fault": fault}, format="json")


def test_enrollment_overview_names_each_window_state(client, windows):
    body = client.get("/api/v1/enrollment").json()
    states = {w["group_code"]: w["state"] for w in body["windows"]}
    assert states == {"NWL-100": "open", "RVH-200": "open", "HPR-300": "closed"}
    assert [p["code"] for p in body["plans"]] == ["GOLD", "SILVER", "BRONZE"]
    open_row = next(w for w in body["windows"] if w["group_code"] == "NWL-100")
    assert open_row["days_left"] == 20


def test_election_posts_payroll_deduction_and_changes_plan(client, windows):
    body = elect(client, "M-1003", "GOLD").json()
    assert body["accepted"] is True
    assert body["election"]["from_plan"] == "SILVER" and body["election"]["to_plan"] == "GOLD"
    assert body["election"]["monthly_premium"] == "21.50"
    assert body["election"]["effective_on"] == "2027-01-01"
    assert body["election"]["payroll_entry_id"].startswith("PR-")
    assert Member.objects.get(employee_id="M-1003").plan.code == "GOLD"
    assert IntegrationEvent.objects.filter(service="payroll", outcome="ok").count() == 1
    assert AuditEvent.objects.filter(action="election.accepted").exists()


def test_closed_window_refuses_and_changes_nothing(client, windows):
    body = elect(client, "M-1004", "GOLD").json()
    assert body["accepted"] is False
    assert any("closed 2026-12-17" in r for r in body["reasons"])
    assert Member.objects.get(employee_id="M-1004").plan.code == "BRONZE"
    assert Election.objects.count() == 0


def test_transient_payroll_failure_retries_then_succeeds(client, windows):
    body = elect(client, "M-1001", "SILVER", "transient").json()
    assert body["accepted"] is True
    outcomes = list(IntegrationEvent.objects.filter(service="payroll").order_by("attempt").values_list("status_code", "outcome"))
    assert outcomes == [(503, "retry"), (200, "ok")]


def test_payroll_outage_leaves_plan_unchanged(client, windows):
    body = elect(client, "M-1002", "BRONZE", "outage").json()
    assert body["accepted"] is False
    assert "plan was not changed" in body["reasons"][0]
    assert Member.objects.get(employee_id="M-1002").plan.code == "GOLD"
    assert Election.objects.count() == 0
    assert IntegrationEvent.objects.filter(service="payroll", outcome="failed").count() == 1


def test_same_plan_unknown_plan_and_unknown_member(client, windows):
    assert elect(client, "M-1001", "GOLD").json()["accepted"] is False
    assert elect(client, "M-1001", "PLATINUM").status_code == 400
    assert elect(client, "M-9999", "GOLD").status_code == 404
    assert elect(client, "M-1001", "SILVER", "bogus").status_code == 400


def test_reset_clears_elections(client, windows):
    elect(client, "M-1003", "GOLD")
    client.post("/api/v1/demo/reset")
    assert Election.objects.count() == 0
    assert Member.objects.get(employee_id="M-1003").plan.code == "SILVER"
