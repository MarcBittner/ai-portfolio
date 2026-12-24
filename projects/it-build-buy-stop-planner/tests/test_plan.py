"""Every expected figure in this file was worked out on paper; the sum stands next to it."""
import itertools
import random

import pytest
from pydantic import ValidationError

from itplanner import solve as solve_module
from itplanner.model import Inputs, capacity, spend, starts, value
from itplanner.solve import compare, solve


def person(skill="data", hours=100, **kw):
    return {"name": f"{skill} person", "skill": skill, "hours": hours, **kw}


def item(id, *options, **kw):
    return {"id": id, "title": id, "asked_by": "Finance", "options": list(options), **kw}


def opt(kind="build", data=0.0, months=1, back=0.0, **kw):
    return {"kind": kind, "effort": {"data": data}, "months": months, "hours_back": back, **kw}


def make(items, people=None, **kw):
    base = {"people": people or [person()], "load": {}, "headcount": 0, "hires": 0, "budget": 100_000,
            "staff_rate": 30, "it_rate": 50, "items": items}
    return Inputs(**{**base, **kw})


def chosen(plan):
    return {c["id"]: (c["kind"], c["start"], c["live"]) for c in plan["choices"]}


def test_capacity_is_what_daily_work_leaves():
    i = make([item("a", opt())], [person(hours=130), person(hours=130, leaves_after=2)], headcount=100, hires=10,
             load={"data": {"base": 20, "per_hire": 2, "per_head": 0.5}})
    # Month 1: 260 - 20 - 20 - 0.5 * 110 = 165. Month 3: 130 - 20 - 20 - 0.5 * 130 = 25.
    assert capacity(i)["data"][:3] == [165, 160, 25]


def test_value_counts_only_the_months_after_going_live():
    i = make([item("a", opt("buy", 10, 2, 20, once=1000, monthly=100, upkeep={"data": 4}))])
    # Start in 1, two months of work, live from 3: ten months. (20*30 - 100 - 4*50) * 10 - 1000 = 2000.
    assert value(i, i.items[0], i.items[0].options[0], 1) == 2000
    assert spend(i.items[0], i.items[0].options[0], 1) == 2000


def test_stopping_something_is_worth_what_it_no_longer_costs():
    i = make([item("old", opt("stop", 10), today={"upkeep": {"data": 30}, "monthly": 500, "hours_back": 20})])
    # Eleven months without: (500 + 30*50 - 20*30) * 11 = 15400.
    assert value(i, i.items[0], i.items[0].options[0], 1) == 15400
    assert chosen(solve(i)) == {"old": ("stop", 1, 2)}


def test_two_that_do_not_fit_together_go_one_after_the_other_the_better_one_first():
    plan = solve(make([item("small", opt(data=100, back=10)), item("big", opt(data=100, back=40))]))
    # big: 11 * 1200 = 13200, small a month later: 10 * 300 = 3000.
    assert chosen(plan) == {"small": ("build", 2, 3), "big": ("build", 1, 2)}
    assert plan["value"] == 16200


def test_a_duty_comes_before_a_better_paid_wish():
    plan = solve(make([item("duty", opt(data=100), due=2), item("wish", opt(data=100, back=40))]))
    assert chosen(plan) == {"duty": ("build", 1, 2), "wish": ("build", 2, 3)}


def test_upkeep_takes_hours_from_later_work():
    first = item("first", opt(data=100, back=100, upkeep={"data": 30}))
    second = item("second", opt(data=80, back=3))
    # After the first is live 70 hours are left and the second needs 80 in one month. Doing the second first is
    # possible but worse: 11 * 90 + 10 * 1500 = 15990 against 11 * 1500 = 16500.
    plan = solve(make([first, second]))
    assert chosen(plan) == {"first": ("build", 1, 2), "second": ("wait", None, None)}
    reason = next(c for c in plan["choices"] if c["id"] == "second")["reason"]
    assert "10 data hours short" in reason


def test_a_vendor_who_has_not_signed_cannot_start():
    o = opt("buy", 10, back=50, health_data=True)
    assert chosen(solve(make([item("ai", o)])))["ai"][0] == "wait"
    assert chosen(solve(make([item("ai", o, agreement=3)])))["ai"] == ("buy", 3, 4)


def test_a_request_waits_for_what_it_needs():
    plan = solve(make([item("reports", opt(data=10, back=50), needs="sync"), item("sync", opt(data=10, months=2))]))
    assert chosen(plan) == {"sync": ("build", 1, 3), "reports": ("build", 3, 4)}


def test_money_is_a_limit():
    a, b = item("a", opt("buy", 1, back=50, once=600)), item("b", opt("buy", 1, back=40, once=600))
    assert {k: v[0] for k, v in chosen(solve(make([a, b], budget=1000))).items()} == {"a": "buy", "b": "wait"}
    assert {k: v[0] for k, v in chosen(solve(make([a, b], budget=1200))).items()} == {"a": "buy", "b": "buy"}


def test_when_the_duties_do_not_fit_the_shortage_is_named_and_a_contractor_closes_it():
    items = [item("duty", opt(data=300, months=2), due=3), item("wish", opt("buy", 1, back=30, once=9000))]
    plan = solve(make(items))
    # 150 hours a month are needed, 100 are there.
    assert plan["fits"] is False
    assert plan["shortages"] == [{"skill": "data", "month": 1, "hours": 50}, {"skill": "data", "month": 2, "hours": 50}]
    fixed = solve(make(items, contractor=True, contractor_rate=90, budget=9500))
    # 100 contractor hours cost 9000, so the wish at 9000 no longer fits into 9500.
    assert fixed["fits"] is True
    assert fixed["contractor_cost"] == 9000
    assert chosen(fixed)["wish"][0] == "wait"


def test_a_duty_without_a_legal_option_is_named():
    plan = solve(make([item("duty", opt("buy", 10, health_data=True), due=3)]))
    assert plan["fits"] is False
    assert plan["impossible"] == ["duty"]


def test_forcing_a_choice_shows_what_it_pushes_out():
    items = [item("pet", opt("build", 500, 5, 5)), item("good", opt(data=100, months=1, back=40))]
    base = solve(make(items))
    assert chosen(base) == {"pet": ("build", 2, 7), "good": ("build", 1, 2)}
    # With 200 hours of work left out of 600, a second good request must give way to the pet.
    items.append(item("next", opt(data=100, back=30)))
    base = solve(make(items))
    assert chosen(base)["pet"][0] == "wait"
    ways = {w["kind"]: w for w in compare(make(items), "pet")}
    assert ways["wait"]["current"] is True
    # good live in 2: 13200. next live in 3: 10 * 900 = 9000. With the pet built from 2 on, next is out and
    # the pet live in 7 gives 6 * 150 = 900: a loss of 8100.
    assert ways["build"]["difference"] == -8100
    assert ways["build"]["changes"] == [{"title": "next", "was": "build, live in month 3", "now": "not now"}]


def test_a_way_that_cannot_be_taken_says_why():
    ways = compare(make([item("a", opt("buy", 10, back=50, health_data=True), opt("build", 700, 6, 50))]), "a")
    by = {w["kind"]: w for w in ways}
    assert "signed" in by["buy"]["blocked"]
    assert "data" in by["build"]["blocked"]


def test_same_optimum_as_trying_everything():
    rng = random.Random(4)
    for _ in range(25):
        items = []
        for n in range(3):
            options = [opt(k, rng.choice([20, 60, 90]), rng.choice([1, 2, 3]), rng.choice([5, 20, 40]),
                           once=rng.choice([0, 500, 2000]), monthly=rng.choice([0, 100]),
                           upkeep={"data": rng.choice([0, 10, 25])}) for k in ("build", "buy")]
            items.append(item(f"i{n}", *options, needs="i0" if n == 2 and rng.random() < 0.5 else "",
                              due=rng.choice([None, None, 4]) if n == 1 else None))
        inputs = make(items, budget=rng.choice([1500, 4000]))
        best = None
        every = [[(o, s) for o in i.options for s in starts(i, o)] + ([] if i.due else [None]) for i in inputs.items]
        room = capacity(inputs)["data"]
        for combo in itertools.product(*every):
            use, money, total, live = [0.0] * 6, 0.0, 0.0, []
            for it, c in zip(inputs.items, combo, strict=True):
                live.append(c[1] + c[0].months if c else 99)
                if not c:
                    continue
                o, s = c
                money += spend(it, o, s)
                total += value(inputs, it, o, s)
                for m in range(1, 7):
                    use[m - 1] += o.effort["data"] / o.months if s <= m < s + o.months else 0
                    use[m - 1] += o.upkeep["data"] if m >= s + o.months else 0
            if money > inputs.budget + 1e-6 or any(u > r + 1e-6 for u, r in zip(use, room, strict=True)):
                continue
            if inputs.items[2].needs and combo[2] and live[0] > combo[2][1]:
                continue
            best = total if best is None else max(best, total)
        plan = solve(inputs)
        assert plan["fits"] is (best is not None)
        if best is not None:
            assert plan["value"] == pytest.approx(best, abs=1)


def test_wrong_input_is_named():
    with pytest.raises(ValidationError, match="not in the list"):
        make([item("a", opt(), needs="ghost")])
    with pytest.raises(ValidationError, match="waits for itself"):
        make([item("a", opt(), needs="b"), item("b", opt(), needs="a")])
    with pytest.raises(ValidationError, match="same id"):
        make([item("a", opt()), item("a", opt())])


def reason(plan, id):
    return next(c for c in plan["choices"] if c["id"] == id)["reason"]


def test_the_reason_counts_the_contractor_hours_a_request_would_need():
    wish = item("wish", opt("buy", 150, back=60, once=1000))
    # 50 contractor hours at 90 cost 4500, with the price 5500. The budget is 5000, so 500 are missing.
    plan = solve(make([wish], contractor=True, contractor_rate=90, budget=5000))
    assert chosen(plan)["wish"][0] == "wait"
    assert "$500 over the budget" in reason(plan, "wish")
    assert "50 contractor hours" in reason(plan, "wish")
    # At 30 dollars an hour 11 * 60 * 30 - 1000 = 18800 comes back; at 400 an hour the contractor costs 20000.
    plan = solve(make([wish], contractor=True, contractor_rate=400))
    assert "$20,000" in reason(plan, "wish") and "$18,800" in reason(plan, "wish")


def test_contractor_hours_already_used_are_not_offered_twice():
    duty = item("duty", opt(data=600, months=6), due=7)
    wish = item("wish", opt(data=150, back=50))
    # The duty takes all 100 hours each month. The wish needs 150 more and the contractor has 130.
    plan = solve(make([duty, wish], contractor=True, contractor_rate=1))
    assert "20 data hours short" in reason(plan, "wish")
    # With 50 hours of the 130 taken by a larger duty, 80 are left: 70 short.
    plan = solve(make([item("duty", opt(data=900, months=6), due=7), wish], contractor=True, contractor_rate=1))
    assert "70 data hours short" in reason(plan, "wish")


def test_a_duty_may_need_another_request_when_hours_are_short():
    plan = solve(make([item("duty", opt(data=500), due=3, needs="first"), item("first", opt(data=10))]))
    assert plan["fits"] is False and plan["impossible"] == []
    assert plan["shortages"] == [{"skill": "data", "month": 2, "hours": 400}]


def test_a_duty_that_waits_too_long_for_another_request_is_named():
    plan = solve(make([item("duty", opt(data=10), due=2, needs="first"), item("first", opt(data=10))]))
    assert plan["impossible"] == ["duty"]
    assert "“first”" in reason(plan, "duty")


def test_other_choices_are_answered_while_the_dates_do_not_fit():
    items = [item("duty", opt(data=300), due=2), item("first", opt(data=10)), item("next", opt(data=10, back=5), needs="first")]
    by = {w["kind"]: w for w in compare(make(items), "next")}
    assert "data hours short" in by["build"]["blocked"]


def test_a_choice_whose_need_comes_too_late_says_so():
    items = [item("first", opt(data=10, months=6)), item("next", opt(data=10, back=5), needs="first")]
    by = {w["kind"]: w for w in compare(make(items), "next")}
    assert "“first”" in by["build"]["blocked"]


def test_a_comparison_that_ran_out_of_time_says_so(monkeypatch):
    real = solve_module._search

    def hurried(*args):
        found = real(*args)
        return found and (*found[:4], False)

    monkeypatch.setattr(solve_module, "_search", hurried)
    by = {w["kind"]: w for w in compare(make([item("a", opt(back=5))]), "a")}
    assert by["wait"]["proven_best"] is False
