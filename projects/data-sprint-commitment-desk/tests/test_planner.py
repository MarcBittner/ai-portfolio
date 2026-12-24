"""Sprints small enough to work out on paper."""
import itertools
import random
from datetime import date

import pytest

from sprintdesk.planner import Item, Person, Problem, Repair, simulate, solve, steady

START = date(2026, 10, 5)  # a Monday


def problem(items, people=None, repairs=(), ahead=1, **kw):
    return Problem(START, people or [Person("P", 5, {"dbt"})], list(items), list(repairs), ahead, hour_cost=100, **kw)


Z = Repair("z", {"P": 20}, late_cost=0)  # 20 h a sprint: 2 h of every working day
FIX = Item("fix", "fix", "dbt", 6, cause="z", removes=1.0)


def ship(id, hours, cost=1000, due=None, **kw):
    return Item(id, "promise", "dbt", hours, cost=cost, due=due, **kw)


def test_a_fix_in_week_one_pays_for_itself_inside_the_sprint():
    # 5 h a day less 2 h of repairs is 3 h. The fix (6 h) is done on day 2, then 8 full days give 40 h.
    # Without the fix the whole sprint holds 30 h.
    plan = solve(problem([FIX, ship("big", 40)], repairs=[Z]))
    assert plan.finish == {"fix": 1, "big": 9}
    without = solve(problem([Item(**{**FIX.__dict__, "pin": "out"}), ship("big", 40)], repairs=[Z]))
    assert without.finish == {}
    assert "big" not in solve(problem([FIX, ship("big", 41)], repairs=[Z])).finish


def test_a_date_on_day_two_goes_before_the_fix():
    plan = solve(problem([FIX, ship("contract", 6, due=date(2026, 10, 6))], repairs=[Z]))
    assert plan.finish == {"contract": 1, "fix": 3}


def test_looking_further_ahead_turns_shipping_into_fixing():
    # Both need 28 h of a 30 h sprint, so only one fits. The fix saves 20 h x 100 = 2000 for each sprint ahead.
    fix = Item("fix", "fix", "dbt", 28, cause="z", removes=1.0)
    assert set(solve(problem([fix, ship("s", 28, 3000)], repairs=[Z], ahead=1)).finish) == {"s"}
    assert set(solve(problem([fix, ship("s", 28, 3000)], repairs=[Z], ahead=2)).finish) == {"fix"}


def test_plan_cost_is_missed_promises_plus_late_deliveries_plus_later_repairs():
    late = Repair("z", {"P": 20}, late_cost=500)
    # Nothing done: 700 missed + 500 late this sprint + (2000 repairs + 500 late) next sprint.
    assert solve(problem([ship("s", 99, 700)], repairs=[late])).cost == pytest.approx(3700)
    # Fix done on day 2 of 10: late deliveries for two tenths of the sprint, nothing after.
    assert solve(problem([FIX], repairs=[late])).cost == pytest.approx(100)


def test_repairs_move_to_the_others_when_the_usual_person_is_away():
    away = [date(2026, 10, d) for d in (5, 6, 7, 8, 9, 12, 13, 14, 15, 16)]
    team = [Person("P", 5, {"dbt"}, off=set(away)), Person("Q", 5, {"dbt"}), Person("R", 5, {"dbt"})]
    # P's 2 h a day land on Q and R, one hour each: 40 h each is the most either can finish.
    assert solve(problem([ship("s", 40)], team, [Z])).finish == {"s": 9}
    assert solve(problem([ship("s", 41)], team, [Z])).finish == {}


def test_work_needs_someone_with_the_skill_and_waits_for_what_it_needs():
    team = [Person("P", 5, {"dbt"}), Person("Q", 5, {"streaming"})]
    second = Item("second", "promise", "streaming", 5, cost=900, needs=("first",))
    plan = solve(problem([ship("first", 10), second], team))
    assert plan.owner == {"first": "P", "second": "Q"} and plan.finish == {"first": 1, "second": 2}
    assert "second" not in solve(problem([ship("first", 10, pin="out"), second], team)).finish


def test_a_must_do_that_cannot_fit_is_reported_and_does_not_empty_the_plan():
    plan = solve(problem([ship("huge", 80, pin="in"), ship("s", 10)]))
    assert plan.finish == {"s": 1} and plan.unmet == ["huge"]


def test_must_do_beats_a_more_expensive_item():
    plan = solve(problem([ship("cheap", 30, 1, pin="in"), ship("dear", 30, 9000)]))
    assert set(plan.finish) == {"cheap"}


def test_a_bad_sprint_shows_what_slips_first():
    p = problem([ship("a", 10, due=date(2026, 10, 9)), ship("b", 18)], repairs=[Z])
    plan = solve(p)
    assert set(plan.finish) == {"a", "b"}
    # Twice the repairs leaves 1 h a day: ten hours in the sprint, five by Friday.
    assert simulate(p, plan.order, 2.0) == {}


def test_work_due_after_the_sprint_costs_nothing_to_leave():
    later, now = ship("later", 30, 9000, due=date(2026, 11, 20)), ship("now", 30, 10)
    assert set(solve(problem([later, now])).finish) == {"now"}


def brute(p):
    best = None
    names = [x.name for x in p.people]
    for combo in itertools.product([None, *names], repeat=len(p.items)):
        if any(o and i.skill not in next(x for x in p.people if x.name == o).skills
               for i, o in zip(p.items, combo, strict=True)):
            continue
        lists = [[i.id for i, o in zip(p.items, combo, strict=True) if o == n] for n in names]
        for perms in itertools.product(*[itertools.permutations(x) for x in lists]):
            order = dict(zip(names, map(list, perms), strict=True))
            done = simulate(p, order)
            cost = p.cost(done)
            best = cost if best is None else min(best, cost)
    return best


def test_the_search_matches_trying_every_owner_and_every_order():
    rng = random.Random(7)
    for _ in range(60):
        items = [Item("f0", "fix", "dbt", rng.randint(4, 25), cause="z", removes=rng.choice([0.5, 0.8, 1.0]))]
        for n in range(3):
            due = rng.choice([None, date(2026, 10, rng.choice([6, 8, 9, 13, 15]))])
            items.append(Item(f"s{n}", "promise", rng.choice(["dbt", "streaming"]), rng.randint(4, 35),
                              cost=rng.randint(1, 9) * 500, due=due))
        team = [Person("P", 5, {"dbt"}), Person("Q", 4, {"dbt", "streaming"})]
        z = Repair("z", {"P": rng.randint(5, 30), "Q": rng.randint(0, 9)}, late_cost=rng.randint(0, 2000))
        p = problem(items, team, [z], ahead=rng.randint(0, 3))
        assert solve(p).cost == pytest.approx(brute(p))


def test_between_equal_plans_the_dear_promise_goes_to_the_person_repairs_do_not_reach():
    # P loses 2 h a day and Q nothing. Either can take either item, until repairs double and P has 10 h left.
    team = [Person("P", 5, {"dbt"}), Person("Q", 5, {"dbt"})]
    for dear, cheap in (("a", "b"), ("b", "a")):
        p = problem([ship(dear, 28, 9000), ship(cheap, 28, 100)], team, [Z])
        plan = steady(p, solve(p), bad=2.0)
        assert plan.owner == {dear: "Q", cheap: "P"} and plan.cost == solve(p).cost


def test_a_steadier_plan_never_drops_work_or_costs_more_than_the_slack():
    rng = random.Random(3)
    for _ in range(30):
        items = [FIX] + [ship(f"s{n}", rng.randint(5, 25), rng.randint(1, 9) * 100) for n in range(4)]
        p = problem(items, [Person("P", 5, {"dbt"}), Person("Q", 4, {"dbt"})], [Z])
        plan = solve(p)
        calm = steady(p, plan, bad=1.5)
        assert set(calm.finish) == set(plan.finish) and calm.cost <= plan.cost * 1.02 + 1e-6
        assert p.cost(simulate(p, calm.order, 1.5)) <= p.cost(simulate(p, plan.order, 1.5)) + 1e-6
