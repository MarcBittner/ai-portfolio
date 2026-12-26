"""The plan: where a limited treatment does the most good before growth settles."""
import itertools
import math
import tracemalloc

import pytest

from fouling import ocean, voyage
from fouling.model import Costs, Port, Reading, Ship, Stay

COSTS = Costs()


def port(name, limit="high"):
    return Port(name=name, mean_temp=20, swing=0, warmest=8, food=0, limit=limit)


def ship(stays, budget=40, start=0):
    return Ship(name="S", fuel=50, budget=budget, slime=start, month=6, stays=[Stay(port=p, days=d, sea=s) for p, d, s in stays])


def learned(ports, *readings):
    rs = [Reading(id=str(i), ship=f"K{i}", port=p, month=6, days=5, slime=s) for i, (p, s) in enumerate(readings)]
    return ocean.learn(ports, rs)


def test_slime_after_a_stay():
    # From 10%, growth 5 a day for 4 days: 100 - 90 * e^-0.2 = 26.31.
    assert ocean.slime_after(10, 5, 4) == pytest.approx(26.314, abs=1e-3)


def test_time_above_the_settling_level_matches_a_fine_sum():
    for start, k, days in ((0, 12, 6), (30, 5, 4), (5, 0.5, 3), (0, 0, 5)):
        n = 20_000
        slow = sum(max(0, ocean.slime_after(start, k, (i + 0.5) * days / n) - voyage.SETTLES) for i in range(n)) * days / n
        assert voyage.excess(start, k, days) == pytest.approx(slow, abs=1e-3)


def test_fuel_bill_of_a_sea_leg():
    # 20% slime, 10 days, 50 t a day at $600, 15% more fuel at full cover, slime wearing off 3% a day.
    mean = 20 * (1 - math.exp(-0.3)) / 0.3
    assert voyage.sea_cost(20, 10, 50, COSTS) == pytest.approx(10 * 50 * 600 * 0.15 * mean / 100)


def slow_best(m, ports, s):
    """The same sum with plain loops, one plan and one ocean at a time."""
    names = {p.name: p for p in ports}
    mean, root = m.joint([(st.port, month) for st, month in zip(s.stays, voyage.months(s))])
    oceans = [mean + root @ row for row in voyage.scenarios(len(s.stays))]
    best = None
    for doses in itertools.product(range(4), repeat=len(s.stays)):
        if sum(voyage.UNITS[d] * st.days for d, st in zip(doses, s.stays)) > s.budget:
            continue
        if any(d > voyage.LEVELS.index(names[st.port].limit) for d, st in zip(doses, s.stays)):
            continue
        total = 0
        for logs in oceans:
            slime, danger = s.slime, 0
            for i, (d, st) in enumerate(zip(doses, s.stays)):
                k = math.exp(logs[i]) * COSTS.grows(d)
                danger += voyage.HAZARD * voyage.excess(slime, k, st.days) / (100 - voyage.SETTLES)
                slime = ocean.slime_after(slime, k, st.days)
                total += voyage.sea_cost(slime, st.sea, s.fuel, COSTS)
                slime *= math.exp(-voyage.WASH * st.sea)
            total += (1 - math.exp(-danger)) * COSTS.barnacles
        total /= len(oceans)
        if best is None or total < best[0] - 1e-9:
            best = (total, doses)
    return best


@pytest.mark.parametrize("budget", [0, 9, 20, 60])
def test_the_plan_is_the_cheapest_of_all_combinations(budget):
    ports = [port("A"), port("B", "low"), port("C")]
    m = learned(ports, ("A", 60), ("C", 12))
    s = ship([("A", 4, 9), ("B", 6, 12), ("C", 3, 5)], budget)
    cost, doses = slow_best(m, ports, s)
    plan = voyage.plan(m, ports, s, COSTS)
    assert plan.cost == pytest.approx(cost)
    assert [voyage.LEVELS.index(x.dose) for x in plan.stays] == list(doses)


def test_scarce_treatment_goes_to_the_port_with_more_growth():
    ports = [port("Calm"), port("Rich")]
    m = learned(ports, ("Calm", 6), ("Rich", 60))
    # 15 units are too few for medium at both ports, which would take 20.
    plan = voyage.plan(m, ports, ship([("Calm", 5, 10), ("Rich", 5, 10)], budget=15), COSTS)
    assert [x.dose for x in plan.stays] == ["low", "medium"]
    assert plan.cost < plan.timer < plan.untreated


def test_each_other_dose_is_priced_with_the_rest_of_the_voyage_planned_again():
    ports = [port("A"), port("B")]
    s = ship([("A", 5, 10), ("B", 5, 10)], budget=20)
    plan = voyage.plan(learned(ports, ("A", 40), ("B", 40)), ports, s, COSTS)
    for x in plan.stays:
        assert x.other[x.dose] == pytest.approx(plan.cost)
        assert min(v for v in x.other.values() if v is not None) == pytest.approx(plan.cost)


def test_a_port_rule_caps_the_dose():
    ports = [port("A", "low")]
    plan = voyage.plan(learned(ports, ("A", 80)), ports, ship([("A", 8, 12)], 100), COSTS)
    assert plan.stays[0].dose == "low"
    assert plan.stays[0].other["high"] is None


def test_the_longest_voyage_stays_small_in_memory():
    ports = [Port(name=f"P{i}", mean_temp=25, swing=2, warmest=3, food=0) for i in range(7)]
    m = ocean.learn(ports, [])
    long = ship([(p.name, 5, 5) for p in ports], budget=1000)
    tracemalloc.start()
    voyage.plan(m, ports, long, COSTS)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert peak < 60e6


def test_a_weaker_treatment_from_the_lab_changes_the_plan():
    # Low and high now stop the same share, so paying four units a day for high is never worth it.
    ports = [port("Rich")]
    m = learned(ports, ("Rich", 60))
    lab = Costs(low=60, medium=60, high=60)
    assert voyage.plan(m, ports, ship([("Rich", 6, 10)]), lab).stays[0].dose == "low"
    assert voyage.plan(m, ports, ship([("Rich", 6, 10)]), Costs(low=0, medium=0, high=0)).stays[0].dose == "off"
