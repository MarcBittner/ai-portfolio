"""The release gate, the fixes and the money, on a store small enough to work out by hand."""

import itertools
import random
from types import SimpleNamespace

import pytest

from routinefit import desk
from routinefit.model import Assumptions, Edge, Routine, Step, Store, parse_roster
from routinefit.rules import (
    Bad,
    Setup,
    advise,
    build_day,
    evaluate,
    survives,
    today_breaks,
    weekly_value,
)
from routinefit.sample import sample
from routinefit.solver import solve


def step(id, start, finish, **kw):
    a, m = start.split()
    b, n = finish.split()
    return Step(
        id=id,
        name=id,
        start_from=Edge(anchor=a, minutes=int(m)),
        finish_by=Edge(anchor=b, minutes=int(n)),
        **{"driver": "fixed", **kw},
    )


def shop(**kw):
    base = {
        "name": "Test", "open": "10:00", "close": "18:00", "floor_units": 6000, "cartons": 0,
        "truck_time": "11:00", "truck_days": 0, "orders_weekday": 10, "orders_weekend": 10,
        "sold_weekday": 100, "sold_weekend": 100, "stockroom_extra_pct": 0, "handhelds": 1,
        "wage": 20, "floor_quiet": 1, "floor_busy": 1, "busy_from": "12:00", "busy_to": "13:00",
        "earliest_start": "06:00", "shift_notice_days": 14, "carrier_am": "13:00",
        "carrier_pm": "17:00", "drift": 1,
        "roster_weekday": "lead 08:00-18:00; trained 08:00-18:00; trained 10:00-18:00",
        "roster_weekend": "lead 08:00-18:00; trained 08:00-18:00; trained 10:00-18:00",
    }  # fmt: skip
    return Store(**{**base, **kw})


COUNT = step(
    "count", "open -120", "open 0", driver="floor_units", minutes_per_unit=0.02,
    who="trained", handheld=True, crew_max=2,
)  # fmt: skip
A = Assumptions()


def ids(e):
    return {o.id: o.passes for o in e.options}


def test_the_count_that_just_fits_and_one_that_does_not():
    r = Routine(name="r", steps=[COUNT])
    # 6,000 units x 0.02 = 120 minutes, exactly the two hours before opening, one handheld.
    assert evaluate(shop(), r, A).status == "go"
    e = evaluate(shop(floor_units=6100), r, A)  # 122 minutes needs a ninth quarter hour
    assert e.status == "no"
    assert e.limits == {"handhelds": True, "trained": False, "people": False, "order": False}
    # A second scanner halves the time. More hours do not, the scanner is already in use.
    # The step may not start before 08:00, so an earlier shift cannot help either.
    assert ids(e) == {
        "as_is": False, "move_shift": False, "add_shift": False, "handheld": True,
        "train": False, "half_floor": True,
    }  # fmt: skip


def test_a_shift_moved_earlier_fixes_a_late_starter():
    late = "lead 08:00-18:00; trained 09:00-18:00; trained 10:00-18:00"
    # The lead has to open up from 08:00 to 09:00, so only the trained person can count,
    # and 2 h of counting do not fit between 09:00 and 10:00.
    r = Routine(
        name="r",
        steps=[COUNT, step("open_up", "open -120", "open -60", fixed_minutes=60, who="lead")],
    )
    e = evaluate(shop(roster_weekday=late, handhelds=1), r, A)
    assert e.status == "no" and [d["fits"] for d in e.days] == [False, True]
    move = next(o for o in e.options if o.id == "move_shift")
    assert move.passes and move.lead_days == 14 and move.extra_hours == 0
    assert "Trained 1 09:00-18:00 becomes 08:00-17:00" in move.detail
    # Not allowed to start before 09:00 there: the same move is off the table.
    e = evaluate(
        shop(earliest_start="09:00", roster_weekday="lead 09:00-18:00; trained 09:00-18:00",
             roster_weekend="lead 09:00-18:00; trained 09:00-18:00"),
        Routine(name="r", steps=[COUNT]), A,
    )  # fmt: skip
    assert not ids(e)["move_shift"]


def test_protected_steps_must_survive_a_call_out():
    pick = step("pick", "open 0", "open 60", fixed_minutes=120, who="trained", crew_max=2,
                protected=True)  # fmt: skip
    r = Routine(name="r", steps=[COUNT.model_copy(update={"minutes_per_unit": 0.0}), pick])
    # Three people: two pick, one stays on the floor. With one missing the floor keeps its
    # one person (never empty) and a single picker cannot do 2 h in 1 h.
    e = evaluate(shop(), r, A)
    assert e.status == "fragile" and {b["bad"] for b in e.bad} == {"call_out"}
    assert e.today, "the count is not to blame, and the desk says so"
    unprotected = r.model_copy(update={"steps": [r.steps[0], pick.model_copy(
        update={"protected": False})]})  # fmt: skip
    assert evaluate(shop(), unprotected, A).status == "go"


def test_a_trained_person_stands_in_for_the_lead_only_on_a_call_out():
    alarm = step("alarm", "open -60", "open 0", fixed_minutes=30, who="lead", protected=True)
    setup = Setup(shop(), Routine(name="r", steps=[COUNT, alarm]))
    assert survives(setup, "plain", Bad("call_out", "Lead 1")).fits
    day = build_day(setup, "plain", Bad("call_out", "Lead 1"))
    assert next(t for t in day.tasks if t.id == "alarm").level == 1
    assert next(t for t in build_day(setup, "plain").tasks if t.id == "alarm").level == 2


def test_late_truck_moves_the_receiving_window_against_closing_time():
    receive = step("receive", "truck 0", "close 0", driver="cartons", minutes_per_unit=3,
                   protected=True)  # fmt: skip
    r = Routine(name="r", steps=[COUNT, receive])
    # 80 cartons x 3 = 4 h. From 13:00 it ends at 17:00; two hours late it would end at 19:00.
    s = shop(cartons=80, truck_days=2, truck_time="13:00")
    e = evaluate(s, r, A)
    assert e.status == "fragile" and [b["bad"] for b in e.bad] == ["truck_late"]
    truck = next(o for o in e.options if o.id == "truck")
    assert truck.passes and truck.detail == "13:00 becomes 11:00"
    assert truck.cost == 2 * A.truck_slot_each


def test_the_week_in_money_by_hand():
    v = weekly_value(Setup(shop(), Routine(name="r", steps=[COUNT])), A, 0, 0)
    # Weekly count: records are 3 days old on average, 98 - 3 x 1 = 95. Daily: 98.
    assert (v["accuracy_before"], v["accuracy_after"]) == (95, 98)
    # Shorts: 5 x 0.9 = 4.5 % against 1.8 %. 70 orders x 2.7 % = 1.89, x $38 = $72.
    assert (v["short_before"], v["short_after"], v["gain_shorts"]) == (4.5, 1.8, 72)
    # Sales: 700 units x 3 % x 0.2 x $42 = $176. Labour: 12 more hours x $20 = $240.
    assert (v["gain_sales"], v["count_hours"], v["count_labour"]) == (176, 12, 240)
    assert v["net"] == 8  # 71.82 + 176.40 - 240


def test_half_the_floor_is_half_the_labour_and_a_day_and_a_half_apart():
    setup = Setup(shop(), Routine(name="r", steps=[COUNT]), count_share=0.5)
    v = weekly_value(setup, A, 0, 0)
    assert v["accuracy_after"] == 97.5  # each rail every second day: half a day old on average
    assert v["count_hours"] == 5  # 7 x 1 h against one full count of 2 h


def test_today_breaks_is_empty_when_only_the_count_is_the_problem():
    assert today_breaks(shop(floor_units=9000), Routine(name="r", steps=[COUNT])) == []


def fake(*options):
    return SimpleNamespace(
        options=[
            SimpleNamespace(id=i, passes=p, lead_days=d, extra_hours=h, value={"net": n})
            for i, p, d, h, n in options
        ]
    )


def test_hours_go_to_the_store_where_they_earn_most():
    a = fake(("as_is", False, 0, 0, 900), ("add_shift", True, 14, 20, 500))
    b = fake(("as_is", False, 0, 0, 900), ("add_shift", True, 14, 28, 800))
    assert advise([a, b], 20, 14) == ["add_shift", "hold"]
    assert advise([a, b], 28, 14) == ["hold", "add_shift"]
    assert advise([a, b], 48, 14) == ["add_shift", "add_shift"]
    assert advise([a, b], 48, 13) == ["hold", "hold"]
    loses = fake(("as_is", True, 0, 0, -10), ("half_floor", True, 0, 0, 40))
    assert advise([loses], 0, 0, change_hurdle=50) == ["hold"]
    assert advise([loses], 0, 0, change_hurdle=30) == ["half_floor"]


@pytest.mark.parametrize("seed", range(25))
def test_advice_is_the_best_of_all_combinations(seed):
    rng = random.Random(seed)
    evals = [
        fake(*[(f"o{i}", rng.random() < 0.8, rng.choice([0, 14, 28]), rng.choice([0, 8, 20, 28]),
                rng.randint(-200, 900)) for i in range(4)])
        for _ in range(4)
    ]  # fmt: skip
    best = 0
    for combo in itertools.product(*[[None, *e.options] for e in evals]):
        real = [o for o in combo if o]
        if all(o.passes and o.lead_days <= 14 for o in real) and sum(
            o.extra_hours for o in real
        ) <= 40:
            best = max(best, sum(o.value["net"] for o in real))
    got = advise(evals, 40, 14)
    total = sum(
        o.value["net"] for e, i in zip(evals, got, strict=True) for o in e.options if o.id == i
    )
    assert total == best


def test_shipped_answers_match_a_fresh_calculation():
    sc, answers = sample(), desk.Answers()
    for s in sc.stores:
        shipped = answers._shipped[desk.key_of(s, sc.routine, sc.assumptions)]
        assert shipped == desk.pack(evaluate(s, sc.routine, sc.assumptions)), s.name


def test_every_sample_plan_keeps_the_rules():
    from test_solver import check

    sc = sample()
    for s in sc.stores:
        for kind in ("truck", "plain", "weekend"):
            for bad in (Bad(), Bad("call_out", parse_roster(s.roster_weekday)[1].name)):
                day = build_day(Setup(s, sc.routine), kind, bad)
                check(day, solve(day))


def test_the_search_stops_when_time_is_up():
    e = evaluate(sample().stores[0], sample().routine, A, seconds=0)
    assert not e.complete and not any(o.passes for o in e.options)
