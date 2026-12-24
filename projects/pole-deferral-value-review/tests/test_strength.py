import itertools
import math
import random

import pytest

from polereview import strength as s


def pole(**kw):
    base = {"pole_id": "1", "species": "douglas fir", "length_ft": 40, "pole_class": "4", "grade": "B",
            "elevation_ft": 0, "conductor_count": 3, "conductor_diameter_in": 0.6, "conductor_height_ft": 33}
    return s.Pole(**(base | kw))


def inputs(circ, shell=None, span=200, angle=0, tension=0, cable=0):
    return s.Inputs(circ, shell if shell is not None else circ, span, angle, tension, cable)


EXAMPLES = {
    "solid": (pole(conductor_diameter_in=0.72, conductor_height_ft=33.5), inputs(33, span=230), 14162, 75899, 5.360),
    "hollow": (pole(species="western red cedar", length_ft=45, pole_class="3", grade="C", conductor_height_ft=38),
               inputs(40, 2.5), 13628, 87586, 6.427),
    "angle": (pole(species="southern pine", length_ft=45, pole_class="2", grade="A", conductor_diameter_in=0.8,
                   conductor_height_ft=38), inputs(39.5, angle=6, tension=2400), 45490, 130162, 2.861),
    "heavy": (pole(pole_class="3", elevation_ft=4200, conductor_diameter_in=0.5, conductor_weight_lb_ft=0.25,
                   conductor_offset_ft=1.5, equipment="transformer", equipment_weight_lb=600, equipment_offset_ft=1.5,
                   equipment_height_ft=27, equipment_area_sqft=6, equipment_face="round"),
              inputs(35, span=160), 16864, 90552, 5.370),
    "cables": (pole(length_ft=45, grade="C", conductor_height_ft=38, cable_count=2, cable_height_ft=24,
                    cable_tension_lb=900, equipment="cabinet", equipment_weight_lb=200, equipment_offset_ft=1,
                    equipment_height_ft=12, equipment_area_sqft=4, equipment_face="flat"),
               inputs(34, span=210, angle=2, tension=1800, cable=1.8), 35151, 83010, 2.362),
}


@pytest.mark.parametrize("name", EXAMPLES)
def test_worked_examples(name):
    p, x, moment, strong, factor = EXAMPLES[name]
    assert sum(load.moment for load in s.loads(p, x)) == pytest.approx(moment, rel=0.01)
    assert s.strength(p, x) == pytest.approx(strong, rel=0.01)
    assert s.factor(p, x) == pytest.approx(factor, rel=0.01)


def test_limits_follow_the_grade():
    assert [round(s.limit(g), 3) for g in "ABC"] == [2.667, 2.0, 1.0]


def test_loading_changes_above_3000_feet():
    assert s.loading(3000).name == "light" and s.loading(3001).name == "heavy"


def random_case(rng):
    p = pole(species=rng.choice(["douglas fir", "southern pine", "western red cedar"]), grade=rng.choice("ABC"),
             length_ft=rng.choice([35, 40, 45, 50]), pole_class=rng.choice("12345"),
             elevation_ft=rng.choice([100, 5000]), conductor_weight_lb_ft=0.3, conductor_offset_ft=rng.choice([0, 1.5]),
             cable_count=rng.choice([0, 1, 3]), cable_height_ft=22, cable_tension_lb=700)
    span = {}
    for name, lo, hi in [("circ", 22, 48), ("shell", 1, 9), ("span", 100, 400), ("angle", 0, 12),
                         ("tension", 0, 4000), ("cable", 0.3, 3)]:
        a, b = sorted((rng.uniform(lo, hi), rng.uniform(lo, hi)))
        span[name] = (a, b)
    return p, span


def test_corners_hold_against_a_grid():
    rng = random.Random(7)
    for _ in range(200):
        p, span = random_case(rng)
        low, high = s.corners(p, span)
        axes = [[a + (b - a) * i / 3 for i in range(4)] for a, b in (span[n] for n in s.INPUTS)]
        found = [s.factor(p, s.Inputs(*values)) for values in itertools.product(*axes)]
        assert min(found) >= low - 1e-9 and max(found) <= high + 1e-9
        assert min(found) == pytest.approx(low) and max(found) == pytest.approx(high)


def test_break_even_circumference_is_the_limit():
    p = pole(conductor_diameter_in=1.1)
    span = {"circ": (15, 40), "shell": (40, 40), "span": (250, 250), "angle": (3, 3), "tension": (2000, 2000),
            "cable": (0, 0)}
    keep_at, replace_at = s.break_even(p, span, "circ")
    assert keep_at == pytest.approx(replace_at, abs=1e-6)

    def at(circ):
        return s.corners(p, span | {"circ": (circ, circ)})
    assert at(keep_at)[0] == pytest.approx(s.limit("B"), abs=1e-6)
    assert s.decide(*at(keep_at + 0.1), s.limit("B")) == "keep"
    assert s.decide(*at(keep_at - 0.1), s.limit("B")) == "replace"


def test_break_even_with_two_unknowns_keeps_a_band_that_needs_both():
    p = pole(conductor_diameter_in=1.1)
    span = {"circ": (15, 40), "shell": (1.5, 5), "span": (250, 250), "angle": (3, 3), "tension": (2000, 2000),
            "cable": (0, 0)}
    keep_at, replace_at = s.break_even(p, span, "circ")
    assert keep_at > replace_at
    middle = (keep_at + replace_at) / 2
    assert s.decide(*s.corners(p, span | {"circ": (middle, middle)}), s.limit("B")) == "measure"


def test_wind_speed_at_the_limit():
    p, x, *_ = EXAMPLES["angle"]
    mph = s.wind_at_limit(p, x)
    assert s.factor(p, x, mph) == pytest.approx(s.limit("A"))
    assert s.factor(p, x, mph + 1) < s.limit("A") < s.factor(p, x, mph - 1)
    assert s.factor(p, x, math.sqrt(8 / 0.00256)) == pytest.approx(s.factor(p, x))
