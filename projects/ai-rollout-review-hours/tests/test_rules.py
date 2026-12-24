"""One gate fails at a time, then recovers."""
from datetime import date, timedelta

import pytest

from rollout.hours import Loan
from rollout.intake import Change, Reviewer
from rollout.rules import Rules, review

AS_OF = date(2026, 3, 2)
OLD, NEW = AS_OF - timedelta(days=40), AS_OF - timedelta(days=5)


def block(team, area, n, failed, ai, lines=100, merged=OLD, risk="low", reviewer="lead", minutes=30, tag=""):
    return [Change(id=f"{team}{area}{ai}{merged}{lines}{tag}{i}", team=team, area=area, risk=risk, author="dev",
                   reviewer=reviewer, ai=ai, lines=lines, review_minutes=minutes, merged=merged, failed=i < failed,
                   cycle_hours=None) for i in range(n)]


# 200 AI changes at 2% against 200 by hand at 4%: gap -2 points, upper end below 5.
GOOD = block("X", "a", 200, 4, True) + block("X", "a", 200, 8, False)
# 160 recent changes of 100 lines in four weeks = 4000 lines a week = 10 h at 400 lines an hour; 12.5 h after +25%.
RECENT = block("X", "a", 80, 0, True, merged=NEW) + block("X", "a", 80, 0, False, merged=NEW)


def run(rows, hours=20, scope=2, loans=(), extra=(), **rules):
    people = [Reviewer("lead", "X", hours, ("a",)), *extra]
    return next(t for t in review(rows, people, {"X": scope}, Rules(**rules), list(loans), AS_OF)["teams"]
                if t["team"] == "X")


def failing(team):
    return [g["key"] for g in team["gates"] if not g["ok"]]


def test_all_gates_pass():
    t = run(GOOD + RECENT)
    assert t["advice"] == "widen" and failing(t) == []
    assert t["options"]["hold"]["need"] == 10 and t["options"]["widen"]["need"] == 12.5


def test_worse_beyond_chance_narrows_and_frees_hours():
    rows = block("X", "a", 200, 24, True) + block("X", "a", 200, 6, False) + RECENT
    t = run(rows)
    assert t["advice"] == "narrow" and "quality" in failing(t)
    assert t["options"]["narrow"]["need"] == 8


def test_unproven_holds_and_a_wider_margin_lets_it_through():
    rows = block("X", "a", 200, 12, True) + block("X", "a", 200, 8, False) + RECENT
    t = run(rows)
    assert t["advice"] == "hold" and failing(t) == ["quality"]
    assert run(rows, margin=8)["advice"] == "widen"


def test_too_few_changes_holds_even_when_they_look_bad():
    t = run(block("X", "a", 20, 12, True) + block("X", "a", 200, 2, False) + RECENT)
    assert t["advice"] == "hold" and "evidence" in failing(t)


def test_skimmed_reviews_block_widening():
    # 800 lines an hour is twice the careful pace, so 100 lines in under 7.5 minutes is a skim.
    skims = block("X", "a", 80, 0, True, merged=NEW, minutes=7, tag="s")
    t = run(GOOD + skims + RECENT)
    assert t["skimmed_pct"] == pytest.approx(22.2) and t["advice"] == "hold" and failing(t) == ["review"]
    assert run(GOOD + skims + RECENT, skim_limit=30)["advice"] == "widen"
    assert run(GOOD + block("X", "a", 80, 0, True, merged=NEW, minutes=7.5) + RECENT[80:])["skimmed_pct"] == 0


def test_a_self_approved_ai_change_in_high_risk_code_blocks_widening():
    own = block("X", "a", 1, 0, True, merged=NEW, risk="high", reviewer="dev")
    t = run(GOOD + RECENT + own)
    assert failing(t) == ["review"] and t["unreviewed_high_risk"] == [own[0].id]
    by_hand = block("X", "a", 1, 0, False, merged=NEW, risk="high", reviewer="dev")
    assert run(GOOD + RECENT + by_hand)["advice"] == "widen"


def test_hours_enough_for_today_but_not_for_more_then_a_loan():
    t = run(GOOD + RECENT, hours=10)
    assert t["advice"] == "hold" and failing(t) == ["hours_after"]
    helper = Reviewer("helper", "Y", 5, ("a",))
    assert run(GOOD + RECENT, hours=10, extra=[helper], loans=[Loan("helper", "X", "a", 2)])["advice"] == "hold"
    t = run(GOOD + RECENT, hours=10, extra=[helper], loans=[Loan("helper", "X", "a", 2.5)])
    assert t["advice"] == "widen" and t["advice_before_loans"] == "hold"


def test_more_code_than_can_be_read_narrows_until_hours_arrive():
    # 10 h needed. 7.5 h covers exactly three quarters and holds; 7 h does not.
    assert run(GOOD + RECENT, hours=7.5)["advice"] == "hold"
    t = run(GOOD + RECENT, hours=7)
    assert t["advice"] == "narrow" and "hours_now" in failing(t)
    helper = Reviewer("helper", "Y", 5, ("a",))
    assert run(GOOD + RECENT, hours=7, extra=[helper], loans=[Loan("helper", "X", "a", 3)])["advice"] == "hold"


def test_top_and_bottom_of_the_ladder():
    assert run(GOOD + RECENT, scope=3)["advice"] == "hold"
    bad = block("X", "a", 200, 24, True) + block("X", "a", 200, 6, False) + RECENT
    assert run(bad, scope=1)["to"] == "Paused"
    assert run(bad, scope=0)["advice"] == "hold"


def test_cost_of_going_against_the_advice():
    # Gap of 9 points on 40 AI changes a fortnight = 3.6 more failed changes. Widening adds 25% of 80 = 20 changes: 5.4.
    rows = block("X", "a", 200, 24, True) + block("X", "a", 200, 6, False) + RECENT
    t = run(rows)
    assert t["compare"]["gap"] == 9
    assert t["options"]["hold"]["extra_failures"] == 3.6
    assert t["options"]["widen"]["extra_failures"] == 5.4


def test_who_is_overloaded():
    r = review(GOOD + RECENT, [Reviewer("lead", "X", 4, ("a",)), Reviewer("other", "X", 9, ("a",))], {}, Rules(), [], AS_OF)
    lead = next(p for p in r["reviewers"] if p["name"] == "lead")
    assert (lead["today"], lead["load_pct"], lead["planned"]) == (10, 250, pytest.approx(lead["planned"]))
    assert lead["planned"] <= 4
