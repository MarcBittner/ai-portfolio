"""Cases worked out by hand. Time is in half days: 0 is Monday morning, 20 is the end of the second Friday."""

import pytest

from installweek.model import Check, Job, Person, Policy, Task, Territory
from installweek.solver import Planner

FRESNO, SACRAMENTO, SEATTLE, SAN_JOSE = "Fresno", "Sacramento", "Seattle", "San Jose"


def person(name, home, manager=False, **kw):
    skills = {k: kw.pop(k) for k in ("mech", "elec", "plc", "robot", "vision", "safety") if k in kw}
    return Person(name=name, home=home, manager=manager, skills=skills, **kw)


def job(id, city, tasks, due, late, **kw):
    return Job(id=id, site=id, city=city, work=id, due=due, late_cost=late,
               tasks=[Task(skill=s, level=lv, days=d) for s, lv, d in tasks], **kw)


def territory(people, jobs, **policy):
    base = {"trip_cost": 0, "change_cost": 0, "manager_hours": 20, "manager_hour_cost": 0}
    return Territory(people=people, jobs=jobs, policy=Policy(**{**base, **policy}))


def test_travel_is_by_distance():
    p = Planner(territory([person("A", SACRAMENTO, plc=3)], [job("j", FRESNO, [("plc", 2, 1)], 5, 100)]))
    assert p.leg(SACRAMENTO, SACRAMENTO) == 0
    assert p.leg(SACRAMENTO, FRESNO) == 1      # about 170 road miles
    assert p.leg(SEATTLE, FRESNO) == 2         # over 300


def test_one_job_timeline_and_lateness():
    # half a day of travel, 2 days of work: ends after half day 5, that is Wednesday noon; due Tuesday: one day late
    t = territory([person("A", SACRAMENTO, plc=3)], [job("j", FRESNO, [("plc", 3, 2)], 2, 1000)])
    plan = Planner(t).solve()
    b = plan.bookings["j"]
    assert (b.travel_start, b.start, b.end) == (0, 1, 5)
    assert b.days_late == 1 and plan.cost == 1000


def test_a_gap_of_one_level_takes_half_as_long_again_and_your_coaching():
    you = person("You", SAN_JOSE, manager=True, plc=3)
    a = person("A", FRESNO, plc=1)
    t = territory([a, you], [job("j", FRESNO, [("plc", 2, 2)], 10, 1000)])
    p = Planner(t)
    fit = p.fit(0, 0)
    assert fit.halves == 6 and fit.coach_hours == 6
    # without anyone to coach the gap cannot be bridged
    t2 = territory([a, person("You", SAN_JOSE, manager=True, plc=1)], t.jobs)
    assert Planner(t2).fit(0, 0) is None


def test_two_levels_short_or_safety_cannot_be_coached():
    you = person("You", SAN_JOSE, manager=True, plc=3, safety=3)
    a = person("A", FRESNO, plc=1, safety=2)
    p = Planner(territory([a, you], [job("x", FRESNO, [("plc", 3, 1)], 5, 1), job("y", FRESNO, [("safety", 3, 1)], 5, 1)]))
    assert p.fit(0, 0) is None and p.fit(0, 1) is None
    assert "PLC level 1, needs 3" in p.why_not(0, 0)


def test_taking_over_a_started_job_costs_half_a_day():
    t = territory([person("A", FRESNO, plc=3), person("B", FRESNO, plc=3)],
                  [job("j", FRESNO, [("plc", 3, 1)], 5, 100, started=True, booked="A")])
    p = Planner(t)
    assert p.fit(0, 0).halves == 2 and p.fit(1, 0).halves == 3


def test_nobody_travels_before_the_site_is_ready():
    late_air = Check(kind="air", have=72, need=90, fixed_by=3)
    t = territory([person("A", FRESNO, plc=3)], [job("j", FRESNO, [("plc", 3, 1)], 3, 500, checks=[late_air])])
    b = Planner(t).solve().bookings["j"]
    assert b.start == 6 and b.days_late == 1      # promised for Wednesday, so Thursday morning
    undated = Check(kind="air", have=72, need=90)
    t = territory([person("A", FRESNO, plc=3)], [job("j", FRESNO, [("plc", 3, 1)], 3, 500, checks=[undated])])
    plan = Planner(t).solve()
    assert plan.held == ["j"] and plan.cost == 12 * 500     # counted as done at the end of week three


@pytest.mark.parametrize("check,ok", [
    (Check(kind="air", have=90, need=90), True),
    (Check(kind="air", have=89.9, need=90), False),
    (Check(kind="dc24", have=8.0, need=10), True),          # load may be 80% of the supply
    (Check(kind="dc24", have=8.1, need=10), False),
    (Check(kind="payload", have=9.0, need=10), True),       # part plus gripper may be 90% of the rating at that reach
    (Check(kind="payload", have=9.1, need=10), False),
    (Check(kind="io", have=23, need=24), False),
    (Check(kind="guarding", have=1, need=1), True),
])
def test_site_checks_are_measured(check, ok):
    assert check.ok is ok


def test_the_obvious_expert_is_not_always_the_answer():
    # B is the only one who can do the stuck job x, unless you go. B is on y, which costs more per day.
    a = person("A", FRESNO, robot=2)
    b = person("B", FRESNO, plc=3, robot=2)
    you = person("You", FRESNO, manager=True, plc=3)
    x = job("x", FRESNO, [("plc", 3, 2)], 2, 1000)
    y = job("y", FRESNO, [("plc", 3, 2)], 2, 5000, booked="B")
    plan = Planner(territory([a, b, you], [x, y], change_cost=1)).solve()
    assert plan.bookings["x"].person == "You" and plan.bookings["y"].person == "B" and plan.cost == 0
    # with 12 hours you cannot do two days (16 hours): B does y first and x after it, two days late
    plan = Planner(territory([a, b, you], [x, y], manager_hours=12, change_cost=1)).solve()
    assert plan.bookings["x"].person == "B" and plan.cost == 2000


def test_a_tired_engineer_keeps_free_days():
    # 9 days of work fit in ten days, but not when 2 of them must stay free
    j = [job("j", FRESNO, [("mech", 2, 9)], 10, 100)]
    assert not Planner(territory([person("A", FRESNO, mech=2, recent_hours=45)], j)).solve().held
    p = Planner(territory([person("A", FRESNO, mech=2, recent_hours=61)], j))
    assert p.solve().held == ["j"]
    assert "2 days free" in p.why_not(0, 0)


def test_days_off_are_skipped_and_nights_are_capped():
    t = territory([person("A", FRESNO, plc=2, off=[1, 2])], [job("j", FRESNO, [("plc", 2, 1)], 3, 100)])
    assert Planner(t).solve().bookings["j"].start == 4
    t = territory([person("A", SACRAMENTO, plc=2)], [job("j", FRESNO, [("plc", 2, 7)], 9, 100)], max_nights=6)
    p = Planner(t)
    assert p.solve().held == ["j"] and "nights" in p.why_not(0, 0)


def test_swap_frees_the_expert_and_uses_the_other_one():
    a = person("A", FRESNO, mech=3, robot=3, plc=1)
    b = person("B", FRESNO, mech=2, robot=2, plc=3)
    stuck = job("stuck", FRESNO, [("plc", 3, 2)], 3, 9000, started=True, booked="A")
    other = job("other", FRESNO, [("robot", 2, 3)], 4, 4000, started=True, booked="B")
    plan = Planner(territory([a, b], [stuck, other])).solve()
    assert {k: v.person for k, v in plan.bookings.items()} == {"stuck": "B", "other": "A"}
    assert plan.cost == 0


def test_plan_equals_brute_force():
    import itertools
    import random
    rng = random.Random(4)
    cities = [FRESNO, SACRAMENTO, SEATTLE, SAN_JOSE]
    for _ in range(25):
        people = [person(n, rng.choice(cities), manager=n == "You", plc=rng.randint(1, 3), robot=rng.randint(1, 3),
                         recent_hours=rng.choice([40, 55])) for n in ("A", "B", "You")]
        jobs = [job(f"j{i}", rng.choice(cities), [(rng.choice(["plc", "robot"]), rng.randint(1, 3), rng.randint(1, 3))],
                    rng.randint(1, 6), rng.choice([100, 700, 3000]), ready_from=rng.choice([1, 3])) for i in range(4)]
        t = territory(people, jobs, trip_cost=50, manager_hour_cost=10)
        p = Planner(t)
        best = float("inf")
        for who in itertools.product(range(4), repeat=4):          # 3 = hold
            held = sum(p.hold_cost(i) for i in range(4) if who[i] == 3)
            runs = [[r for o in itertools.permutations([i for i in range(4) if who[i] == w]) if (r := p.replay(w, o))]
                    for w in range(3)]
            for combo in itertools.product(*runs):
                if sum(r["hours"] for r in combo) <= 20:
                    best = min(best, held + sum(r["cost"] for r in combo))
        assert p.solve().cost == best
