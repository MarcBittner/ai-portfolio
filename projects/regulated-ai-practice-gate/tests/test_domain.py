from practicegate import engine
from practicegate.session import fid


def found(case):
    return {fid(f): f for f in engine.check(engine.CASES[case]["items"])}


def test_autonomy_with_oversight_is_fine():
    assert "PE-AUTO-001:loyalty-churn-agent" not in found("holdout")


def test_autonomous_regulated_agent_needs_client_compliance_officer():
    assert "compliance officer" in found("holdout")["PE-AUTO-001:adverse-event-intake"]["blocked"]
    assert found("main")["PE-AUTO-001:booking-concierge-agent"]["blocked"] is None


def test_unapproved_work_needs_no_lead_review_or_security_review_yet():
    h = found("main")
    assert "PE-SEC-001:trial-enrollment-dashboard" not in h and "PE-REV-001:trial-enrollment-dashboard" not in h


def test_more_missing_controls_rank_higher():
    assert found("holdout")["PE-IAM-001:adverse-event-intake"]["priority"] == 21
    assert found("main")["PE-IAM-001:guest-ops-report-automation"]["priority"] == 21


def test_reassigning_agent_work_to_fde_clears_the_delivery_finding():
    items = engine.apply_fix(engine.CASES["main"]["items"], "PE-DEL-001", "prior-auth-triage-agent")
    assert not any(f["rule"] == "PE-DEL-001" for f in engine.check(items))
