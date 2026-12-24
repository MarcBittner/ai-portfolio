from datetime import date, timedelta

import pytest

from fixqueue import rules

TODAY = date(2030, 3, 15)


def day(n):
    return TODAY + timedelta(days=n)


def alert(tool, seen, severity="high", resource="bucket-a", check="public-bucket"):
    return {"tool": tool, "resource": resource, "check": check, "severity": severity, "seen": day(seen)}


ASSET = {"env": "production", "exposed": True, "data": "customer"}


def merged(alerts, assets=None):
    findings, noise = rules.triage(alerts, assets or {"bucket-a": ASSET})
    return findings, noise


def test_three_tools_reporting_one_problem_make_one_finding_dated_from_the_first():
    findings, _ = merged([alert("a", -2), alert("b", -5, "medium"), alert("c", -1)])
    (f,) = findings
    assert f["tools"] == ["a", "b", "c"] and f["first_seen"] == day(-5)
    assert f["severity"] == "critical" and f["due"] == day(-5 + 7)


def test_context_lowers_an_empty_sandbox_resource():
    findings, _ = merged([alert("a", 0)], {"bucket-a": {"env": "sandbox", "exposed": False, "data": "none"}})
    assert findings[0]["severity"] == "medium" and findings[0]["due"] == day(90)


@pytest.mark.parametrize("extra,why", [({"public_by_design": True}, "by design"), ({"deleted": True}, "no longer")])
def test_noise_is_set_aside_with_a_reason(extra, why):
    findings, noise = merged([alert("a", 0)], {"bucket-a": ASSET | extra})
    assert not findings and why in noise[0]["why"]


def test_informational_alerts_are_noise():
    findings, noise = merged([alert("a", 0, "info")])
    assert not findings and len(noise) == 1


def finding(**over):
    f = merged([alert("a", -5)])[0][0]
    f.update(owner="Data team", ticket_done=True,
             config={"block_public_access": False, "policy_principal": "*"},
             followup={"block_public_access": True, "policy_principal": "app-role"})
    return f | over


def test_a_done_ticket_does_not_close_a_finding_the_cloud_still_shows():
    f = finding()
    result = rules.rescan(f, TODAY)
    assert not result["passed"] and "Block Public Access" in result["evidence"]
    assert f["status"] == "reopened" and f["reopens"] == 1 and not f["ticket_done"]
    assert f["due"] == day(2) and f["closed_on"] is None


def test_only_a_passing_rescan_closes_and_records_whether_it_was_in_time():
    f = finding()
    rules.rescan(f, TODAY)
    rules.followup(f, TODAY)
    assert f["status"] == "closed" and f["closed_on"] == TODAY and f["within_sla"] is True
    with pytest.raises(rules.Refused):
        rules.rescan(f, TODAY)


def test_a_late_fix_is_recorded_as_late():
    f = finding()
    rules.followup(f, day(3))
    assert f["within_sla"] is False


def test_an_exposed_critical_finding_cannot_be_accepted():
    with pytest.raises(rules.Refused, match="cannot be accepted"):
        rules.accept(finding(), "Head of Security", "Access logs are reviewed every day", 30, TODAY)


def high():
    f = finding()
    f.update(severity="high", exposed=False, due=day(10))
    return f


@pytest.mark.parametrize("approver,control,days,why", [
    ("Data team", "Access logs are reviewed every day", 30, "own risk"),
    ("   ", "Access logs are reviewed every day", 30, "Name an approver"),
    ("Head of Security", "ok", 30, "compensating control"),
    ("Head of Security", "Access logs are reviewed every day", 91, "90 days"),
])
def test_an_acceptance_needs_another_approver_a_control_and_an_end(approver, control, days, why):
    with pytest.raises(rules.Refused, match=why):
        rules.accept(high(), approver, control, days, TODAY)


def test_an_expired_acceptance_puts_the_finding_back_on_its_first_clock():
    f = high()
    rules.accept(f, "Head of Security", "Access logs are reviewed every day", 30, TODAY)
    assert rules.status(f, day(30)) == "accepted"
    assert rules.status(f, day(31)) == "open" and f["due"] == day(10)


@pytest.mark.parametrize("block,principal,says", [
    (True, "*", "Block Public Access is on"),
    (False, "export-service-role", "the bucket policy names one role"),
])
def test_a_passing_bucket_check_reports_only_what_it_saw(block, principal, says):
    f = finding(config={"block_public_access": block, "policy_principal": principal})
    result = rules.rescan(f, TODAY)
    assert result["passed"] and says in result["evidence"]
    assert ("names one role" in result["evidence"]) == (principal != "*")
    assert ("Block Public Access is on" in result["evidence"]) == block
