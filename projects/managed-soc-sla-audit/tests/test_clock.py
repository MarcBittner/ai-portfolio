"""Every expected minute here was worked out by hand from the event times. Critical: triage 15, escalate 30."""
import pytest
from helpers import case, ev, terms

from slaaudit.clock import rule


def test_a_robot_acknowledgement_does_not_stop_the_triage_clock():
    log = [ev(0, "siem", "alert_fired"), ev(1, "provider", "case_opened"), ev(1, "provider", "automatic_ack"),
           ev(41, "provider", "analyst_started"), ev(44, "provider", "closed", "benign")]
    r = rule(case(), log, terms())
    assert (r.triage.minutes, r.triage.met, r.outcome) == (41, False, "contest")
    lenient = rule(case(), log, terms(automatic_ack_counts=True))
    assert (lenient.triage.minutes, lenient.outcome) == (1, "agreed_met")


def test_a_pause_with_no_question_we_received_does_not_stop_the_clock():
    log = [ev(0, "siem", "alert_fired"), ev(10, "provider", "analyst_started"),
           ev(15, "provider", "clock_paused"), ev(465, "provider", "clock_resumed"),
           ev(477, "provider", "escalated", "phone")]
    r = rule(case(), log, terms())
    assert (r.escalate.minutes, r.escalate.paused, r.outcome) == (477, 0, "contest")
    their_way = rule(case(), log, terms(pause_needs="any_pause"))
    assert (their_way.escalate.minutes, their_way.escalate.paused, their_way.outcome) == (27, 450, "agreed_met")


def test_a_pause_counts_only_while_our_answer_is_outstanding():
    # Paused 10 to 200, but we had the question from 12 and answered at 22: ten minutes are ours, the rest are not.
    log = [ev(0, "siem", "alert_fired"), ev(5, "provider", "analyst_started"),
           ev(10, "provider", "clock_paused"), ev(12, "us", "question_received"), ev(22, "us", "answered"),
           ev(200, "provider", "clock_resumed"), ev(210, "provider", "escalated", "phone")]
    r = rule(case(), log, terms())
    assert (r.escalate.minutes, r.escalate.paused, r.escalate.met) == (200, 10, False)


def test_our_own_slow_answer_is_ruled_in_the_providers_favour():
    log = [ev(0, "siem", "alert_fired"), ev(5, "provider", "analyst_started"),
           ev(10, "provider", "clock_paused"), ev(10, "us", "question_received"), ev(130, "us", "answered"),
           ev(131, "provider", "clock_resumed"), ev(140, "provider", "escalated", "pager")]
    r = rule(case(met=False), log, terms())
    assert (r.escalate.minutes, r.escalate.met, r.outcome) == (20, True, "in_their_favour")


def test_a_downgrade_after_the_deadline_changes_nothing():
    log = [ev(0, "siem", "alert_fired"), ev(10, "provider", "analyst_started"),
           ev(31, "provider", "severity_changed", "medium"), ev(90, "provider", "escalated", "ticket")]
    r = rule(case(), log, terms())
    # Still critical, so the ticket is not a valid channel either and nobody acknowledged it.
    assert (r.severity, r.escalate.minutes, r.escalate.met) == ("critical", None, False)
    assert rule(case(), log, terms(downgrades_count="always")).outcome == "agreed_met"


def test_a_downgrade_in_time_moves_the_deadline():
    log = [ev(0, "siem", "alert_fired"), ev(10, "provider", "analyst_started"),
           ev(30, "provider", "severity_changed", "medium"), ev(90, "provider", "escalated", "ticket")]
    r = rule(case(), log, terms())
    assert (r.severity, r.escalate.limit, r.escalate.minutes, r.outcome) == ("medium", 240, 90, "agreed_met")
    assert rule(case(), log, terms(downgrades_count="never")).outcome == "contest"


def test_an_upgrade_starts_the_shorter_limit_from_that_moment():
    log = [ev(0, "siem", "alert_fired"), ev(20, "provider", "analyst_started"),
           ev(50, "provider", "severity_changed", "critical"), ev(75, "provider", "escalated", "phone")]
    r = rule(case("medium"), log, terms())
    # 50 + 30 = 80 minutes, well under the 240 a medium case would have had.
    assert (r.severity, r.escalate.limit, r.escalate.minutes, r.escalate.met) == ("critical", 80, 75, True)
    assert r.triage.met


def test_a_wrong_channel_counts_from_when_we_acknowledged_it():
    log = [ev(0, "siem", "alert_fired"), ev(5, "provider", "analyst_started"),
           ev(20, "provider", "escalated", "email"), ev(200, "us", "acknowledged"), ev(230, "us", "contained")]
    r = rule(case(), log, terms())
    assert (r.escalate.minutes, r.escalate.met) == (200, False)
    assert r.split == {"provider": 20, "handoff": 180, "us": 30}


def test_a_case_closed_as_benign_that_we_reopened_is_missed_even_inside_the_limit():
    log = [ev(0, "siem", "alert_fired"), ev(5, "provider", "analyst_started"),
           ev(12, "provider", "closed", "benign"), ev(25, "us", "reopened"), ev(60, "us", "contained")]
    r = rule(case(), log, terms())
    assert (r.escalate.minutes, r.escalate.met, r.outcome, r.incident) == (25, False, "contest", True)


def test_exactly_on_the_limit_is_met_and_one_second_over_is_not():
    def outcome(m):
        return rule(case(), [ev(0, "siem", "alert_fired"), ev(5, "provider", "analyst_started"),
                             ev(m, "provider", "escalated", "phone")], terms()).escalate
    assert outcome(30).met
    late = outcome(30 + 1 / 60)
    assert not late.met and late.minutes == 31


@pytest.mark.parametrize("log", [
    [ev(5, "provider", "analyst_started"), ev(20, "provider", "escalated", "phone")],
    [ev(0, "siem", "alert_fired")],
    [ev(0, "siem", "alert_fired"), ev(-3, "provider", "analyst_started")],
    [ev(0, "siem", "alert_fired"), ev(5, "provider", "analyst_started"), ev(-9, "us", "contained")],
])
def test_a_case_with_a_hole_in_its_record_is_never_contested(log):
    r = rule(case(), log, terms())
    assert r.outcome == "cannot_prove" and r.why


def test_a_few_seconds_between_two_systems_are_forgiven():
    log = [ev(0, "siem", "alert_fired"), ev(-0.5, "provider", "analyst_started"), ev(9, "provider", "closed", "benign")]
    r = rule(case(), log, terms())
    assert (r.triage.minutes, r.outcome) == (0, "agreed_met")


def test_the_providers_later_proof_waits_for_our_own_record():
    log = [ev(0, "siem", "alert_fired"), ev(5, "provider", "analyst_started"),
           ev(52, "provider", "escalated", "phone")]
    call = {"by": "provider", "event": "escalated", "detail": "phone", "reference": "call 7781"}
    assert rule(case(), log, terms()).outcome == "contest"
    r = rule(case(), log + [ev(24, proof="claimed", **call)], terms())
    assert (r.outcome, r.if_confirmed) == ("contest", "agreed_met")
    r = rule(case(), log + [ev(24, proof="confirmed", **call)], terms())
    assert (r.outcome, r.if_confirmed, r.escalate.minutes) == ("agreed_met", None, 24)


def test_proof_of_the_wrong_thing_does_not_help():
    log = [ev(0, "siem", "alert_fired"), ev(5, "provider", "analyst_started"),
           ev(20, "provider", "escalated", "email"), ev(200, "us", "acknowledged"),
           ev(20, "provider", "escalated", "email", "msg 12", "claimed")]
    r = rule(case(), log, terms())
    assert r.if_confirmed == "contest" and r.if_confirmed_why.startswith("They used email")


def test_each_miss_names_the_clause_it_rests_on():
    log = [ev(0, "siem", "alert_fired"), ev(1, "provider", "automatic_ack"), ev(41, "provider", "analyst_started")]
    assert rule(case(), log, terms()).rests_on == ["automatic_ack_counts"]
    late_phone = [ev(0, "siem", "alert_fired"), ev(5, "provider", "analyst_started"),
                  ev(52, "provider", "escalated", "phone")]
    assert rule(case(), late_phone, terms()).rests_on == []


def test_the_notification_clock_shows_both_readings():
    log = [ev(0, "siem", "alert_fired"), ev(9, "provider", "analyst_started"),
           ev(14, "provider", "finding", "mailbox read"), ev(480, "provider", "escalated", "phone"),
           ev(485, "us", "acknowledged"), ev(500, "us", "contained")]
    n = rule(case(data="member_data"), log, terms()).notice
    # 72 hours from 15:14 and from 23:00 UTC on 10 November; 60 days from 10 November is 9 January.
    assert n["provider_knew"] == "2026-11-10T15:14:00+00:00" and n["we_knew"] == "2026-11-10T23:00:00+00:00"
    assert n["customer_by_provider"] == "2026-11-13T15:14:00+00:00"
    assert n["customer_by_us"] == "2026-11-13T23:00:00+00:00"
    assert n["outer_limit"] == "2027-01-09" and n["passed"]
    assert rule(case(data="none"), log, terms()).notice is None
