"""Every expected number here was worked out by hand from the pages listed in the test."""

from datetime import UTC, datetime

from oncallplan.model import Change, Page, Person
from oncallplan.replay import needs_signoff, recommend, replay_rule

# Offset -8: 10:00 UTC is 02:00 local (night), 20:00 UTC is 12:00 local (day).
PEOPLE = {"Engineer A": Person("Engineer A", -8.0, True)}


def page(pid, when, *, open_min=5, outcome="self_cleared", sev="sev2", kind="availability", boundary="commercial"):
    fired = datetime.fromisoformat(when).replace(tzinfo=UTC)
    incident = "INC-1" if outcome == "incident" else ""
    return Page(pid, fired, "api-latency", boundary, sev, kind, open_min, outcome, "Engineer A", incident)


def test_hold_removes_short_noise_and_delays_the_real_page():
    pages = [
        page("p1", "2026-12-01T10:00", open_min=4),
        page("p2", "2026-12-02T10:00", open_min=8),
        page("p3", "2026-12-03T20:00", open_min=45, outcome="action"),
    ]
    r = replay_rule(pages, Change(hold=10), PEOPLE)
    assert (r.pages_before, r.pages_after, r.night_before, r.night_after) == (3, 1, 2, 0)
    assert r.safe and r.delays == {"p3": 10}


def test_hold_longer_than_a_real_page_stayed_open_loses_it():
    r = replay_rule([page("p1", "2026-12-01T10:00", open_min=9, outcome="incident")], Change(hold=10), PEOPLE)
    assert r.lost == ["p1"] and not r.safe


def test_hold_past_the_severity_budget_is_late():
    pages = [page("p1", "2026-12-01T10:00", open_min=60, outcome="action", sev="sev1")]
    assert replay_rule(pages, Change(hold=5), PEOPLE).safe
    assert replay_rule(pages, Change(hold=10), PEOPLE).late == ["p1"]


def test_grouping_may_not_fold_a_real_page_into_a_noise_page():
    noise_first = [
        page("p1", "2026-12-01T10:00", outcome="no_action"),
        page("p2", "2026-12-01T10:20", outcome="action"),
    ]
    assert replay_rule(noise_first, Change(group=30), PEOPLE).hidden == ["p2"]
    real_first = [
        page("p1", "2026-12-01T10:00", outcome="action", open_min=30),
        page("p2", "2026-12-01T10:20", outcome="action"),
        page("p3", "2026-12-01T10:40", outcome="action"),
    ]
    r = replay_rule(real_first, Change(group=30), PEOPLE)
    assert r.safe and r.pages_after == 2  # p3 is 40 minutes after p1, so it pages again


def test_grouping_may_not_swallow_a_higher_severity():
    pages = [
        page("p1", "2026-12-01T10:00", outcome="action", sev="sev3"),
        page("p2", "2026-12-01T10:10", outcome="action", sev="sev1"),
    ]
    assert replay_rule(pages, Change(group=30), PEOPLE).hidden == ["p2"]


def test_ticket_is_only_safe_when_the_real_work_can_wait_for_morning():
    low = [page("p1", "2026-12-01T10:00", outcome="action", sev="sev3")]
    r = replay_rule(low, Change(ticket=True), PEOPLE)
    assert r.safe and r.pages_after == 0 and r.tickets == 1
    high = [page("p1", "2026-12-01T10:00", outcome="action", sev="sev2")]
    assert replay_rule(high, Change(ticket=True), PEOPLE).late == ["p1"]


def test_mute_loses_every_real_page():
    pages = [page("p1", "2026-12-01T10:00"), page("p2", "2026-12-01T11:00", outcome="action", sev="sev3")]
    r = replay_rule(pages, Change(mute=True), PEOPLE)
    assert r.pages_after == 0 and r.lost == ["p2"]


def test_recommendation_takes_the_gentlest_change_that_removes_the_most():
    pages = [page(f"n{i}", f"2026-12-0{i}T10:00", open_min=7) for i in range(1, 5)]
    pages.append(page("real", "2026-12-06T10:00", open_min=50, outcome="action"))
    change, result = recommend(pages, PEOPLE)
    assert change == Change(hold=10) and result.pages_after == 1


def test_recommendation_is_none_when_every_change_would_lose_something():
    pages = [page("p1", "2026-12-01T10:00", open_min=3, outcome="action", sev="sev1")]
    change, result = recommend(pages, PEOPLE)
    assert change is None and result.pages_after == 1


def test_security_signal_inside_fedramp_needs_a_named_sign_off():
    inside = [page("p1", "2026-12-01T10:00", kind="security", boundary="fedramp")]
    outside = [page("p1", "2026-12-01T10:00", kind="security")]
    assert needs_signoff(inside, Change(group=30))
    assert not needs_signoff(inside, Change())
    assert not needs_signoff(outside, Change(group=30))


def test_grouping_may_not_fold_a_real_page_into_one_that_is_already_over():
    # p1 is over at 10:05. The new failure at 10:20 would reach nobody.
    pages = [
        page("p1", "2026-12-01T10:00", outcome="action", open_min=5),
        page("p2", "2026-12-01T10:20", outcome="action"),
    ]
    assert replay_rule(pages, Change(group=30), PEOPLE).hidden == ["p2"]
