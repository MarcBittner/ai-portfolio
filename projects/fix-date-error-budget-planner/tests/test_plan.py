"""Every expected value here was worked out by hand first."""
import itertools
import random
from datetime import date, timedelta

import pytest

from fixplan import model, plan
from fixplan.model import Week

MON = date(2026, 3, 2)


def ago(n):
    return (MON - timedelta(days=n)).isoformat()


def week(changes, engineers=None, incidents=(), **client):
    c = {"id": "a", "name": "A", "slo": 99.9, "reserve_pct": 0, "window_days": list(range(7)), "notice_days": 0}
    clients = [{**c, **client}, {**c, "id": "b", "name": "B"}]
    engineers = engineers or [{"id": "e1", "name": "E1", "hours": [40, 40], "access": ["a", "b"]}]
    base = {"client": "a", "downtime": 10, "hours": 2, "rank": "high"}
    return Week(start=MON, clients=clients, engineers=engineers, incidents=list(incidents),
                changes=[{**base, "id": f"c{i}", "title": f"c{i}", **x} for i, x in enumerate(changes)])


def placed(w):
    r = plan.solve(w)
    assert plan.broken_rules(w, r.placed) == []
    return {k: v[0] for k, v in r.placed.items()}


def due_on(day, rank="high"):
    return {"date": (MON + timedelta(days=day - {"high": 30, "exploited": 14, "moderate": 90}[rank])).isoformat(),
            "rank": rank}


def test_three_nines_over_28_days_is_40_minutes_and_19_seconds():
    assert model.allowance(99.9) == pytest.approx(40.32)


def test_an_incident_leaves_the_window_on_its_28th_day():
    w = week([], incidents=[{"client": "a", "date": ago(26), "minutes": 35}])
    assert [round(model.usable(w, "a", d), 2) for d in (0, 1, 2)] == [5.32, 5.32, 40.32]


def test_a_fix_waits_for_old_downtime_to_leave_the_window():
    old = [{"client": "a", "date": ago(26), "minutes": 35}]
    assert placed(week([due_on(5)], incidents=old)) == {"c0": 2}


def test_a_fix_due_before_the_budget_returns_is_late_and_goes_out_on_the_first_day_it_can():
    w = week([due_on(1)], incidents=[{"client": "a", "date": ago(26), "minutes": 35}])
    r = plan.report(w)
    row = r["changes"][0]
    assert (row["state"], row["day"]) == ("late", 2)
    assert [x["why"] for x in row["days"]] == ["budget", "budget"]
    assert "10 min needed, 5.3 left" in row["days"][0]["text"]


def test_planned_downtime_that_the_contract_leaves_out_needs_no_budget():
    old = [{"client": "a", "date": ago(3), "minutes": 40}]
    assert placed(week([due_on(1)], incidents=old, planned_counts=False)) == {"c0": 0}
    assert placed(week([due_on(1)], incidents=old)) == {}


def test_two_fixes_fit_a_small_budget_only_when_they_share_a_restart():
    two = [{**due_on(3), "downtime": 12}, {**due_on(3), "downtime": 9}]
    old = [{"client": "a", "date": ago(3), "minutes": 25}]
    assert len(placed(week(two, incidents=old))) == 1
    both = placed(week([{**x, "shares_restart": True} for x in two], incidents=old))
    assert both["c0"] == both["c1"]


def test_the_reserve_is_kept_back():
    one = [{**due_on(3), "downtime": 35}]
    assert placed(week(one)) == {"c0": 0}
    assert placed(week(one, reserve_pct=20)) == {}


def test_exploited_fix_takes_the_hours_when_both_cannot_be_done():
    e = [{"id": "e1", "name": "E1", "hours": [4, 0], "access": ["a"]}]
    assert list(placed(week([{**due_on(5), "hours": 4}, {**due_on(5, "exploited"), "hours": 4}], e))) == ["c1"]


def test_many_smaller_misses_can_outweigh_one_larger():
    # one fix of 8 hours at 40 points against four of 2 hours at 15 points: 60 is more than 40
    e = [{"id": "e1", "name": "E1", "hours": [8, 0], "access": ["a"]}]
    rows = [{**due_on(5), "hours": 8}, *[{**due_on(5, "moderate"), "hours": 2, "downtime": 1}] * 4]
    assert sorted(placed(week(rows, e))) == ["c1", "c2", "c3", "c4"]


def test_one_engineer_runs_one_client_a_day():
    got = placed(week([due_on(5), {**due_on(5), "client": "b"}]))
    assert sorted(got.values()) == [0, 1]


def test_notice_freeze_and_closed_days():
    w = week([due_on(13)], notice_days=2, window_days=[0, 1, 2, 3],
             freeze_from="2026-03-04", freeze_to="2026-03-05")
    assert [model.closed(w, "a", d) for d in range(5)] == ["notice", "notice", "freeze", "freeze", "no window"]
    assert placed(w) == {"c0": 7}


def test_a_reliability_fix_worth_nothing_is_not_planned_and_a_useful_one_is():
    fix = {"rank": "reliability", "date": None}
    assert placed(week([{**fix, "prevents": 0}, {**fix, "prevents": 18}])) == {"c1": 0}


def test_work_without_anyone_with_access_says_so():
    e = [{"id": "e1", "name": "E1", "hours": [40, 40], "access": ["b"]}]
    row = plan.report(week([due_on(2)], e))["changes"][0]
    assert row["state"] == "missed" and {x["why"] for x in row["days"]} == {"access"}


def test_a_fix_due_after_the_two_weeks_is_never_called_missed():
    e = [{"id": "e1", "name": "E1", "hours": [0, 0], "access": ["a"]}]
    assert plan.report(week([due_on(20)], e))["changes"][0]["state"] == "can wait"


def test_the_checker_sees_a_plan_that_breaks_a_rule():
    e = [{"id": "e1", "name": "E1", "hours": [3, 3], "access": ["a"]}]
    w = week([{**due_on(5), "downtime": 30}, {**due_on(5), "downtime": 30}], e, notice_days=1)
    text = " ".join(plan.broken_rules(w, {"c0": (0, "e1"), "c1": (1, "e1")}))
    assert "notice" in text and "budget" in text and "hours" in text


def test_the_solver_matches_a_full_search_on_small_random_weeks():
    rnd = random.Random(7)
    for _ in range(12):
        rows = [{"rank": (rank := rnd.choice(["high", "exploited", "moderate"])), **due_on(rnd.randint(-1, 3), rank),
                 "client": rnd.choice("ab"), "downtime": rnd.choice([4, 15, 25]), "hours": rnd.choice([2, 4, 6]),
                 "shares_restart": rnd.random() < .5} for _ in range(3)]
        e = [{"id": "e1", "name": "E1", "hours": [8, 0], "access": ["a", "b"]},
             {"id": "e2", "name": "E2", "hours": [4, 0], "access": ["b"]}]
        w = week(rows, e, incidents=[{"client": "a", "date": ago(25), "minutes": 20}], window_days=[0, 2, 3, 4])
        slots = [None, *itertools.product(range(5), ("e1", "e2"))]
        best = min(plan.cost(w, p) for combo in itertools.product(slots, repeat=3)
                   if not plan.broken_rules(w, p := {f"c{i}": s for i, s in enumerate(combo) if s}))
        assert plan.cost(w, plan.solve(w).placed) == pytest.approx(best, abs=1e-3)
