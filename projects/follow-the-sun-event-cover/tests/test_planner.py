from datetime import date
from itertools import product

import pytest
from test_rules import CLOCK_CHANGE, person, scenario, show

from nightcover.model import Absence, Move
from nightcover.planner import closers, plan, reasons
from nightcover.rules import Week, breaks
from nightcover.sample import sample


def test_the_plan_equals_trying_every_roster_by_hand_size():
    """One movable person, four rostered days and every allowed shift: small enough to try them all."""
    team = [person("LA", days=[1, 2, 3, 5]), person("LN", city="London", movable=False),
            person("N", "network", movable=False)]
    shows = [show(day=1, people=6000), show(day=2, people=9000), show(day=5, people=2000)]
    s = scenario(team, shows, budget=170, max_late_nights=2)
    w = Week(s)
    best = None
    for combo in product(["as_rostered", "noon", "late", "later", "rest"], repeat=4):
        moves = [Move(person="LA", day=d, shift=o) for d, o in zip([1, 2, 3, 5], combo) if o != "as_rostered"]
        if breaks(w, moves):
            continue
        r = w.evaluate(moves)
        if r["cost"] <= 170:
            key = (round(r["at_risk"], 3), r["cost"])
            best = key if best is None or key < best else best
    p = plan(s, extra_shifts=0)
    assert (round(p["result"]["at_risk"], 3), p["result"]["cost"]) == best
    assert p["proven"]


def test_less_money_never_gives_less_risk_and_the_budget_holds():
    risks = []
    for budget in (0, 400, 1200, 5000):
        s = sample()
        s.settings.budget = budget
        p = plan(s)
        assert p["result"]["cost"] <= budget
        assert breaks(Week(s), p["moves"]) == []
        risks.append(p["result"]["at_risk"])
    assert risks == sorted(risks, reverse=True)
    assert risks[0] > risks[-1]


def test_a_cost_free_plan_can_still_be_no_change():
    s = scenario([person("LA", movable=False)])
    assert plan(s)["moves"] == []


def test_the_clock_change_asks_for_a_later_end():
    team = [person("A", days=[2]), person("B", days=[2], start="09:00", end="18:00"),
            person("LN", city="London", movable=False)]
    shows = [show(day=2, people=9000)]
    normal = plan(scenario(team, shows, budget=9999))
    moved = plan(scenario(team, shows, week=CLOCK_CHANGE, budget=9999))
    assert "later" not in {m.shift for m in normal["moves"] if m.day == 2}
    assert "later" in {m.shift for m in moved["moves"] if m.day == 2}


def test_repair_after_an_absence_keeps_the_past_and_moves_few_people():
    s = sample()
    first = plan(s)
    gone = next(m for m in first["moves"] if m.shift in ("late", "later") and m.day in (3, 4) and "desk" in m.person)
    s.absences = [Absence(person=gone.person, day=gone.day, days=2)]
    hurt = Week(s).evaluate(first["moves"])
    assert hurt["at_risk"] > first["result"]["at_risk"]
    fixed = plan(s, adopted=first["moves"])
    assert fixed["result"]["at_risk"] < hurt["at_risk"]
    past = {(m.person, m.day, m.shift) for m in first["moves"] if m.day < gone.day}
    assert past == {(m.person, m.day, m.shift) for m in fixed["moves"] if m.day < gone.day}
    assert not [m for m in fixed["moves"] if m.person == gone.person and gone.day <= m.day < gone.day + 2]


def test_a_change_after_the_plan_is_agreed_must_be_worth_a_call():
    s = sample()
    first = plan(s)["moves"]
    s.absences = [Absence(person="LA-desk-3", day=4, days=2)]
    s.settings.change_worth = 0
    many = plan(s, adopted=first)
    s.settings.change_worth = 5000
    few = plan(s, adopted=first)
    s.settings.change_worth = 10_000_000
    none = plan(s, adopted=first)
    assert none["changes"] == []
    assert 0 < len(few["changes"]) <= len(many["changes"])
    saved = few["before"]["at_risk"] - few["result"]["at_risk"]
    assert saved >= 5000 * len(few["changes"])
    assert few["result"]["at_risk"] >= many["result"]["at_risk"]


def test_the_newest_absence_decides_what_is_already_over():
    s = sample()
    first = plan(s)["moves"]
    s.absences = [Absence(person="LA-desk-1", day=1), Absence(person="LA-network-1", day=4)]
    fixed = plan(s, adopted=first)
    assert all(c["day"] >= 4 for c in fixed["changes"])


def test_london_has_already_worked_the_day_of_the_call():
    s = sample()
    first = plan(s)
    s.absences = [Absence(person="LA-desk-1", day=2, days=1)]
    fixed = plan(s, adopted=first["moves"])
    london = lambda moves: {(m.person, m.shift) for m in moves if m.day <= 2 and m.person.startswith("LN")}
    assert london(first["moves"]) == london(fixed["moves"])


def test_each_move_has_a_reason_that_is_true():
    s = sample()
    p = plan(s)
    w = Week(s)
    for r in reasons(s, p["moves"]):
        without = [m for m in p["moves"] if (m.person, m.day) != (r["person"], r["day"])]
        if r["kind"] == "rest":
            assert breaks(w, without)
            continue
        if r["why"]:
            assert breaks(w, without)
            without.append(Move(person=r["person"], day=r["day"], shift="rest"))
        more = w.evaluate(without)["at_risk"] - p["result"]["at_risk"]
        assert more == pytest.approx(r["people_hours"]) and more > 0


def test_money_does_not_replace_a_missing_engineer():
    """Two shows at once and one engineer: only a second engineer closes it."""
    team = [person("D", start="08:00", end="02:00", movable=False), person("LN", city="London", movable=False),
            person("L", "lead", start="12:00", end="01:00", movable=False),
            person("N", "network", start="15:00", end="00:00", movable=False)]
    s = scenario(team, [show(name="Big"), show(name="Small", people=2000)], budget=100)
    by = {c["key"]: c for c in closers(s, plan(s)["moves"])}
    assert by["money"]["at_risk"] == by["now"]["at_risk"] == 14000
    assert by["hire-network-Los Angeles"]["at_risk"] == 0


def test_no_move_is_left_that_buys_nothing():
    s = sample()
    s.week = CLOCK_CHANGE
    p = plan(s)
    assert {r["kind"] for r in reasons(s, p["moves"])} <= {"cover", "rest"}
    assert len(p["moves"]) < 25


def test_the_sample_week_starts_on_a_monday():
    assert sample().week == date(2027, 2, 8) and sample().week.weekday() == 0
