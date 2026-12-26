"""The shared forecast: what one ship's test patch teaches about each port."""
import math

import numpy as np
import pytest

from fouling import ocean
from fouling.model import Port, Reading


def port(name, mean=20, swing=0, food=0, **kw):
    return Port(name=name, mean_temp=mean, swing=swing, warmest=8, food=food, **kw)


PORTS = [port("A"), port("B"), port("C", mean=5)]


def reading(slime, at="A", days=5, ship="S1", month=6, source="sensor", id="r"):
    return Reading(id=id, ship=ship, port=at, month=month, days=days, slime=slime, source=source)


def test_growth_rate_from_a_patch_reading():
    # 30% after 5 days: -100 / 5 * ln(0.7) = 7.13 points a day.
    assert ocean.rate(30, 5) == pytest.approx(7.1335, abs=1e-4)


def test_water_temperature_follows_the_season():
    p = port("X", mean=12, swing=7)
    assert p.temperature(8) == pytest.approx(19)
    assert p.temperature(2) == pytest.approx(5)


def test_one_reading_moves_the_forecast_by_the_share_worked_out_by_hand():
    before = ocean.learn(PORTS, []).forecast("A", 6)
    after = ocean.learn(PORTS, [reading(60)]).forecast("A", 6)
    y = math.log(ocean.rate(60, 5))
    # At 20 degrees and average food only the common level, the port and the season count.
    known = ocean.SD_LEVEL**2 + ocean.SD_PORT**2 + ocean.SD_SEASON**2
    noise = ocean.reading_sd(60, "sensor") ** 2 + ocean.SD_STAY**2 + ocean.SD_SHIP**2
    share = known / (known + noise)
    assert after.mean == pytest.approx(before.mean + share * (y - before.mean))
    assert after.sd == pytest.approx(math.sqrt(known * (1 - share)))


def test_order_of_readings_does_not_matter():
    rs = [reading(30, "A", id="1"), reading(45, "B", ship="S2", id="2"), reading(20, "A", ship="S3", id="3")]
    a, b = (ocean.learn(PORTS, x).forecast("A", 6) for x in (rs, rs[::-1]))
    assert (a.mean, a.sd) == pytest.approx((b.mean, b.sd))


def test_a_neighbour_learns_less_than_the_port_itself():
    base, seen = ocean.learn(PORTS, []), ocean.learn(PORTS, [reading(60)])
    up = {p: seen.forecast(p, 6).mean - base.forecast(p, 6).mean for p in "AB"}
    assert up["A"] > up["B"] > 0


def many(n=6, slime=30):
    return [reading(slime, ship=f"K{i}", id=f"k{i}") for i in range(n)]


def test_the_same_odd_reading_is_held_at_a_known_port_and_used_at_a_new_one():
    known = ocean.learn(PORTS, [*many(), reading(2, id="odd")])
    assert known.status["odd"].state == "held"
    assert ocean.learn(PORTS, [reading(12, "B", id="odd")]).status["odd"].state == "used"
    clean = ocean.learn(PORTS, many())
    assert known.forecast("A", 6).mean == pytest.approx(clean.forecast("A", 6).mean)


def test_a_diver_who_contradicts_the_sensor_takes_out_all_its_readings():
    rs = [*many(), reading(25, "B", ship="S9", id="early"), reading(2, ship="S9", id="odd"),
          reading(32, ship="S9", source="diver", id="dive")]
    m = ocean.learn(PORTS, rs)
    assert [m.status[i].state for i in ("early", "odd", "dive")] == ["dropped", "dropped", "used"]
    assert m.bad_sensors == {"S9"}


def test_a_diver_who_agrees_releases_a_held_reading():
    rs = [*many(), reading(2, ship="S9", id="odd"), reading(3, ship="S9", source="diver", id="dive")]
    m = ocean.learn(PORTS, rs)
    assert m.status["odd"].state == "used"
    assert m.bad_sensors == set()


def test_a_diver_elsewhere_says_nothing_about_a_reading():
    m = ocean.learn(PORTS, [*many(), reading(2, ship="S9", id="odd"), reading(3, "B", ship="S9", source="diver", id="dive")])
    assert m.status["odd"].state == "held"


def test_forecasts_are_judged_before_the_reading_is_used():
    m = ocean.learn(PORTS, [reading(30)])
    first = ocean.learn(PORTS, []).forecast("A", 6)
    assert m.status["r"].expected == pytest.approx(ocean.slime_after(0, math.exp(first.mean), 5))
    assert m.status["r"].low < m.status["r"].expected < m.status["r"].high


def test_the_recursive_posterior_equals_a_plain_least_squares_solution():
    rng = np.random.default_rng(4)
    rs = [reading(float(rng.uniform(15, 60)), "ABC"[i % 3], ship=f"S{i % 4}", month=1 + i % 12, id=str(i)) for i in range(20)]
    m = ocean.learn(PORTS, rs)
    used = [r for r in rs if m.status[r.id].state == "used"]
    x = np.array([m.row(r.port, r.month, r.ship) for r in used])
    y = np.array([math.log(ocean.rate(r.slime, r.days)) for r in used])
    w = np.diag([1 / (ocean.reading_sd(r.slime, r.source) ** 2 + ocean.SD_STAY**2) for r in used])
    prior = np.linalg.inv(m.prior_cov)
    beta = np.linalg.solve(prior + x.T @ w @ x, prior @ m.prior_mean + x.T @ w @ y)
    assert m.mean == pytest.approx(beta)
