from dataclasses import replace
from datetime import date, timedelta

import pytest

from auditodds import plan
from auditodds.main import sample
from auditodds.plan import Settings, exposure, tally
from auditodds.records import Contract, Item, read_all

TODAY = date(2026, 11, 16)
S = Settings(TODAY, date(2026, 1, 31), date(2026, 2, 1), date(2027, 1, 31), 14)


def one(control, day, ok=True, pending=False, n=0):
    return Item(control, f"{control}-{day}-{n}", day, ok, "" if ok else "x", pending=pending)


def test_projection_worked_out_by_hand():
    # In the last 84 days 168 records and 12 failures: 2 a day, one failure a week.
    items = [one("CHG-2", TODAY - timedelta(days=d), n=n) for d in range(84) for n in range(2)]
    items = [replace(i, ok=False) if k < 12 else i for k, i in enumerate(items)]
    end = TODAY + timedelta(days=28)
    start = TODAY - timedelta(days=100)
    assert tally(items, "CHG-2", 14, S, start, end, False)[:2] == (168 + 56, 12 + 4)
    # A fix that works from day 14 leaves the 13 days before it: 13 / 7 = 1.9, counted as 2.
    assert tally(items, "CHG-2", 14, S, start, end, True)[:2] == (168 + 56, 12 + 2)


def test_failures_before_the_window_do_not_count_and_no_fix_removes_those_inside():
    items = [one("CHG-1", date(2026, 3, 5), ok=False), one("CHG-1", date(2026, 5, 5), ok=False)]
    end = date(2026, 11, 16)
    assert tally(items, "CHG-1", 7, S, date(2026, 2, 1), end, True)[1] == 2
    assert tally(items, "CHG-1", 7, S, date(2026, 4, 1), end, True)[1] == 1


def test_a_review_still_due_is_saved_only_if_the_fix_is_in_time():
    items = [one("VEN-1", TODAY + timedelta(days=d), ok=False, pending=True) for d in (5, 20)]
    end = TODAY + timedelta(days=60)
    assert tally(items, "VEN-1", 10, S, S.start, end, False)[1] == 2
    assert tally(items, "VEN-1", 10, S, S.start, end, True)[1] == 1


def test_exposure_rules():
    c = Contract("A", 1000, date(2027, 3, 31), no_gap=True, clean_opinion=True)
    assert exposure(c, 0.25, 0, date(2027, 3, 14)).at_risk == 250
    assert exposure(c, 0.25, 59, date(2027, 3, 14)).at_risk == 1000
    assert exposure(c, 0.25, 0, date(2027, 4, 1)).at_risk == 1000
    assert exposure(replace(c, clean_opinion=False), 0.25, 0, date(2027, 3, 31)).at_risk == 0


@pytest.fixture(scope="module")
def data():
    return read_all(sample(), TODAY)


def test_budget_is_kept_and_more_budget_is_never_worse(data):
    last = None
    for budget in (0, 6, 14, 30):
        best = plan.search(*data, replace(S, budget=budget))["best"]
        assert best["days"] <= budget
        assert last is None or best["at_risk"] <= last + 1
        last = best["at_risk"]


def test_the_no_gap_clause_holds_the_window_and_a_letter_moves_it(data):
    items, deals = data
    held = plan.search(items, deals, S)
    assert (held["best"]["start"], held["best"]["gap"]) == (date(2026, 2, 1), 0)
    softer = [replace(d, no_gap=False) for d in deals]
    freed = plan.search(items, softer, S)
    assert freed["best"]["start"] == date(2026, 4, 1)
    # What the desk promised for the phone call is what the new search finds.
    assert freed["best"]["at_risk"] == pytest.approx(held["ask"]["at_risk"])
    assert freed["ask"] is None


def test_no_plan_is_shorter_than_three_months_or_leaves_too_long_a_gap(data):
    items, deals = data
    s = replace(S, longest_gap=30)
    softer = [replace(d, no_gap=False) for d in deals]
    best = plan.search(items, softer, s)["best"]
    assert best["gap"] <= 30
    assert not plan.long_enough(date(2026, 11, 2), date(2027, 1, 31))
    assert plan.long_enough(date(2026, 11, 1), date(2027, 1, 31))
