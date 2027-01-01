"""Moves, their price for the other promises, and the last day on which they still work. Worked out on paper."""
from datetime import date

import pytest
from test_engine import plan

from rescuedesk import advice, engine
from rescuedesk.model import to_index

Q = {"id": "Q", "name": "Other promise", "to": "Risk"}


def two_promises(q_due):
    """A does three days for Q, then two days for P. P is due on Friday and its review would fall on Monday."""
    return plan([{"id": "b", "days": 3, "promise": "Q"}, {"id": "a", "days": 2}],
                promises=[{"id": "P", "name": "Promise", "to": "Credit", "due": "2027-01-15"}, {**Q, "due": q_due}])


def option(review, kind, **want):
    return next(o for o in review["options"] if o["moves"][0]["kind"] == kind
                and all(o["moves"][0].get(k) == v for k, v in want.items()))


def test_putting_it_first_works_when_the_other_promise_has_room():
    r = advice.review(two_promises("2027-01-18"), "P")
    assert r["chance"] == 0
    assert r["safe_date"] == "2027-01-18"
    o = option(r, "first")
    assert o["verdict"] == "holds"
    assert o["chances"] == {"P": 100, "Q": 100}


def test_putting_it_first_is_refused_when_it_breaks_the_other_promise():
    # Q is due on Friday too. With P first, A builds b Wed to Fri and its review falls on Monday.
    r = advice.review(two_promises("2027-01-15"), "P")
    o = option(r, "first")
    assert o["chances"] == {"P": 100, "Q": 0}
    assert o["verdict"] == "breaks" and o["breaks"] == ["Other promise"]
    assert r["recommended"]["moves"][0]["kind"] == "owner", "B can build a and A still ends b on Thursday, reviewed on Friday"
    assert r["recommended"]["chances"] == {"P": 100, "Q": 100}


def test_the_last_day_a_handover_may_come():
    # One day of work and a review on Friday: it has to be there on Thursday morning.
    p = plan([{"id": "a", "days": 1, "handover": "h"}],
             handovers=[{"id": "h", "what": "events", "team": "Data", "due": "2027-01-12"}])
    h = advice.review(p, "P")["handovers"][0]
    assert h["needed_by"] == "2027-01-14" and h["spare_days"] == 2


def test_no_handover_date_can_save_a_promise_that_is_too_big():
    p = plan([{"id": "a", "days": 9, "handover": "h"}],
             handovers=[{"id": "h", "what": "events", "team": "Data", "due": "2027-01-12"}])
    assert advice.review(p, "P")["handovers"][0]["needed_by"] is None


def test_the_last_day_on_which_cutting_scope_still_works():
    # Five days, two can wait. On Thursday morning three are done, so the rest is dropped and the review is on Friday.
    # On Friday morning four are done and the review falls on Monday.
    p = plan([{"id": "a", "days": 5, "cut": {"what": "export", "days": 2}}])
    r = advice.review(p, "P")
    assert r["recommended"]["moves"][0]["kind"] == "cut"
    assert r["decide_by"] == "2027-01-14"


def test_a_slip_breaks_the_promise_and_the_workaround_saves_it_until_wednesday():
    hand = {"id": "h", "what": "events", "team": "Data", "due": "2027-01-12",
            "workaround": {"what": "nightly copy", "days": 1}}
    p = plan([{"id": "a", "days": 1, "handover": "h"}], handovers=[hand])
    assert advice.review(p, "P")["chance"] == 100
    p = advice.apply(p, [{"kind": "slip", "handover": "h", "days": 5}])
    assert p.handovers[0].due == date(2027, 1, 19)
    r = advice.review(p, "P")
    assert r["chance"] == 0
    assert r["causes"][0]["kind"] == "handover" and r["causes"][0]["chance"] == 0, "late even on its new day"
    assert r["recommended"]["moves"] == [{"kind": "workaround", "handover": "h"}]
    # Start on Wednesday: build Wed Thu, review Fri.
    assert r["decide_by"] == "2027-01-13"
    after = advice.apply(p, r["recommended"]["moves"])
    assert advice.review(after, "P")["chance"] == 100


def test_two_small_moves_are_joined_when_one_is_not_enough():
    # a Mon to Wed, review Thu, b Fri to Tue, review Wed 20. Each cut wins one day, Monday 18 needs both.
    # Each cut alone leaves the chance at 0, so the search has to see the day that was won.
    p = plan([{"id": "a", "days": 3, "cut": {"what": "one", "days": 1}},
              {"id": "b", "days": 3, "after": ["a"], "cut": {"what": "two", "days": 1}}],
             promises=[{"id": "P", "name": "Promise", "to": "Credit", "due": "2027-01-18"}])
    r = advice.review(p, "P")
    assert sorted(m["item"] for m in r["recommended"]["moves"]) == ["a", "b"]
    assert [(o["gain"], o["days_earlier"]) for o in r["options"] if o["moves"][0]["kind"] == "cut"] == [(0, 1), (0, 1)]


def test_when_nothing_helps_the_answer_is_a_date_that_holds():
    r = advice.review(plan([{"id": "a", "days": 9}]), "P")
    assert r["recommended"]["moves"] == [{"kind": "date", "promise": "P", "due": "2027-01-22"}]
    # Nine days: Mon 11 to Thu 21, review Fri 22.
    assert advice.review(advice.apply(plan([{"id": "a", "days": 9}]), r["recommended"]["moves"]), "P")["chance"] == 100


def test_the_new_date_is_the_one_that_holds_in_enough_runs():
    history = [{"estimate": 1, "actual": r} for r in (0.9, 1, 1.2, 1.5, 2)] * 3
    p = plan([{"id": "a", "days": 9}], history=history)
    r = advice.review(p, "P")
    moved = advice.apply(p, [{"kind": "date", "promise": "P", "due": r["safe_date"]}])
    assert advice.review(moved, "P")["chance"] >= 80


def test_support_weeks_are_exchanged_so_nobody_does_more():
    support = [{"monday": "2027-01-11", "person": "A"}, {"monday": "2027-01-18", "person": "B"}]
    p = plan([{"id": "a", "days": 3}], support=support)
    r = advice.review(p, "P")
    assert r["chance"] == 0
    after = advice.apply(p, option(r, "support")["moves"])
    assert [s.person for s in after.support] == ["B", "A"]
    assert option(r, "support")["chances"]["P"] == 100


def test_a_support_week_can_only_change_hands_before_it_starts():
    # The promise has room until the 29th, so the change would still pay off inside the week of Monday 18 (day 5).
    support = [{"monday": "2027-01-18", "person": "A"}, {"monday": "2027-02-01", "person": "B"}]
    hand = {"id": "h", "what": "events", "team": "Data", "due": "2027-01-15"}
    p = plan([{"id": "a", "days": 1.2, "handover": "h"}], support=support, handovers=[hand], support_share=1,
             promises=[{"id": "P", "name": "Promise", "to": "Credit", "due": "2027-01-29"}])
    move = [{"kind": "support", "monday": "2027-01-18", "to": "B"}]
    assert advice.decide_by(p, move, engine.draw(p), "P") == 5
    started = p.model_copy(update={"today": date(2027, 1, 19)})
    assert not [m for m in advice.candidates(started, "P") if m["kind"] == "support" and m["monday"] == "2027-01-18"]


def test_the_reviewer_who_becomes_the_owner_hands_the_review_over():
    after = advice.apply(plan([{"id": "a", "days": 3}]), [{"kind": "owner", "item": "a", "to": "B"}])
    assert (after.items[0].owner, after.items[0].reviewer) == ("B", "A")


def test_what_the_table_promises_is_what_the_change_gives(sample):
    r = advice.review(sample, None)
    for o in r["options"][:6]:
        after = advice.apply(sample, o["moves"])
        again = engine.chances(after, engine.simulate(after, engine.draw(after)))
        assert {k: round(v) for k, v in again.items()} == o["chances"], o["en"]


def test_no_option_touches_days_away_or_adds_people(sample):
    for o in advice.review(sample, None)["options"]:
        after = advice.apply(sample, o["moves"])
        assert [p.away for p in after.people] == [p.away for p in sample.people]
        assert len(after.support) == len(sample.support)


def test_the_last_day_to_decide_is_the_last_one_that_holds(sample):
    p = advice.apply(sample, advice.review(sample, None)["recommended"]["moves"])
    p = advice.apply(p, [{"kind": "slip", "handover": "events", "days": 5}])
    r = advice.review(p, "exposure")
    day = to_index(p.today, date.fromisoformat(r["decide_by"]))
    new = advice.apply(p, r["recommended"]["moves"])
    on = advice.chance_if_decided_on(p, new, engine.draw(p), "exposure", [day, day + 1])
    assert round(on[0]) >= p.hold_at > round(on[1])


def test_the_sample_shows_the_rule_the_conflict_the_failure_and_the_recovery(sample):
    r = advice.review(sample, None)
    assert r["promise"] == "exposure" and not r["holds"]
    assert option(r, "first")["breaks"] == ["Replay a rule on past weeks before it goes live"]
    assert r["recommended"]["moves"][0]["kind"] == "support" and r["recommended"]["verdict"] == "holds"
    p = advice.apply(sample, r["recommended"]["moves"])
    assert advice.review(p, "exposure")["holds"]
    p = advice.apply(p, [{"kind": "slip", "handover": "events", "days": 5}])
    r = advice.review(p, "exposure")
    assert not r["holds"] and r["causes"][0]["kind"] == "handover"
    assert r["recommended"]["moves"] == [{"kind": "workaround", "handover": "events"}]
    assert all(q["holds"] for q in advice.review(advice.apply(p, r["recommended"]["moves"]), "exposure")["promises"])


def test_the_recommended_change_says_what_it_frees(sample):
    # In the usual run Ines builds the live count in the week of 25 January. By 15 February the work is through.
    why = advice.review(sample, None)["why"]
    assert why == ['Then in the week of Monday 25 January Ines is free for "Open instalments per merchant, live".']


def test_the_note_says_the_same_in_both_languages(sample):
    note = advice.review(sample, None)["note"]
    assert "Wednesday 17 February is at risk" in note["en"] and "mercredi 17 février est menacée" in note["fr"]
    assert "decide by Monday 25 January" in note["en"] and "au plus tard le lundi 25 janvier" in note["fr"]


def test_a_move_that_names_something_unknown_is_refused(sample):
    for move in ({"kind": "cut", "item": "zz"}, {"kind": "owner", "item": sample.items[0].id, "to": "Nobody"},
                 {"kind": "workaround", "handover": "zz"}, {"kind": "support", "monday": "2030-01-07", "to": "A"}):
        with pytest.raises(advice.NotPossible):
            advice.apply(sample, [move])


def test_the_note_promises_no_certainty():
    p = plan([{"id": "a", "days": 1}])
    note = advice.review(p, "P")["note"]
    assert "forecast: more than 99%." in note["en"] and "plus de 99 %" in note["fr"]
