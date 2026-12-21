from datetime import date

from legalplan.rules import Coverage, MemberFacts, coverage_line, evaluate_eligibility
from legalplan.service import unsupported_numbers


def test_eligible_when_active_and_no_waiting_period():
    member = MemberFacts("active", "GOLD", date(2025, 1, 15))
    rule = Coverage("will_estate", 100, 0, False)
    decision = evaluate_eligibility(member, "will_estate", {"status": "active", "plan_code": "GOLD"}, rule, date(2026, 12, 20))
    assert decision.eligible
    assert decision.coverage_percent == 100
    assert decision.reasons == []


def test_waiting_period_blocks_until_enough_days():
    member = MemberFacts("active", "SILVER", date(2026, 12, 5))
    rule = Coverage("will_estate", 80, 30, False)
    decision = evaluate_eligibility(member, "will_estate", {"status": "active", "plan_code": "SILVER"}, rule, date(2026, 12, 20))
    assert not decision.eligible
    assert decision.days_enrolled == 15
    assert any("Waiting period is 30 days" in reason for reason in decision.reasons)


def test_terminated_member_is_refused_and_plan_mismatch_is_named():
    member = MemberFacts("terminated", "BRONZE", date(2024, 9, 1))
    rule = Coverage("identity_theft", 100, 30, False)
    decision = evaluate_eligibility(member, "identity_theft", {"status": "terminated", "plan_code": "GOLD"}, rule, date(2026, 12, 20))
    assert not decision.eligible
    assert any("terminated" in reason for reason in decision.reasons)
    assert any("does not match" in reason for reason in decision.reasons)


def test_uncovered_matter_type_is_refused():
    member = MemberFacts("active", "BRONZE", date(2024, 6, 1))
    rule = Coverage("contract_review", 0, 0, False)
    decision = evaluate_eligibility(member, "contract_review", {"status": "active", "plan_code": "BRONZE"}, rule, date(2026, 12, 20))
    assert not decision.eligible
    assert any("does not cover Contract review" in reason for reason in decision.reasons)


def test_missing_rule_is_refused():
    member = MemberFacts("active", "GOLD", date(2025, 1, 15))
    decision = evaluate_eligibility(member, "family_consult", {"status": "active", "plan_code": "GOLD"}, None, date(2026, 12, 20))
    assert not decision.eligible
    assert any("no rule" in reason.lower() for reason in decision.reasons)


def test_coverage_line_wording():
    assert coverage_line("Contract review", Coverage("contract_review", 100, 0, False)) == "Contract review: covered at 100% after no waiting period."
    assert coverage_line("Will", Coverage("will_estate", 80, 30, False)) == "Will: covered at 80% after a 30-day waiting period."
    assert coverage_line("Fee", Coverage("family_consult", 0, 0, False)) == "Fee: not covered under this plan."


def test_guard_flags_numbers_not_in_plan_facts():
    facts = "Covered at 100% after no waiting period. Covered at 80% after a 30-day waiting period."
    assert unsupported_numbers("Estate planning is covered at 100% with no wait.", facts) == []
    assert sorted(unsupported_numbers("Estate planning costs $450 and is covered at 85%.", facts)) == ["$450", "85%"]
    assert unsupported_numbers("There is a 60-day wait.", facts) == ["60-day"]


def test_election_refused_outside_window_and_for_same_plan():
    from legalplan.rules import Window, evaluate_election, window_state

    today = date(2026, 12, 20)
    open_window = Window(date(2026, 12, 10), date(2027, 1, 9))
    assert window_state(open_window, today) == "open"
    assert evaluate_election("active", "SILVER", "GOLD", open_window, today) == []
    assert any("already on GOLD" in r for r in evaluate_election("active", "GOLD", "GOLD", open_window, today))
    closed = Window(date(2026, 11, 1), date(2026, 12, 17))
    assert any("closed 2026-12-17" in r for r in evaluate_election("active", "SILVER", "GOLD", closed, today))
    upcoming = Window(date(2026, 12, 25), date(2027, 1, 9))
    assert any("opens 2026-12-25" in r for r in evaluate_election("active", "SILVER", "GOLD", upcoming, today))
    assert any("no enrollment window" in r for r in evaluate_election("active", "SILVER", "GOLD", None, today))
    assert any("terminated" in r for r in evaluate_election("terminated", "SILVER", "GOLD", open_window, today))
