"""Two suspects, told apart by four groups and Fisher's exact test."""

import random

from scipy.stats import fisher_exact
from test_trace import small

from hotjoint import suspects


def test_fisher_matches_the_example_in_scipys_documentation():
    assert abs(suspects.fisher(8, 2, 1, 5) - 0.034965034965034975) < 1e-12


def test_fisher_matches_scipy():
    rng = random.Random(1)
    for _ in range(300):
        a, b, c, d = (rng.randint(0, 30) for _ in range(4))
        assert abs(suspects.fisher(a, b, c, d) - fisher_exact([[a, b], [c, d]]).pvalue) < 1e-9


def test_a_cool_joint_under_little_load_counts_for_neither_side():
    rec = small(
        work_orders="WO1,S1,2026-01-05,1,customer\nWO1,S2,2026-01-05,1,customer\n",
        issues="WO1,W-1,A-1,36\n",
        readings="S1,2026-06-01,39,2\nS2,2026-06-01,40,2\n",
    )
    groups, set_aside = suspects.four_groups(rec, reported=None)
    assert set_aside == 1
    assert groups[("first", "other")] == (0, 1)


def test_heat_is_scaled_by_the_square_of_the_load():
    assert suspects.is_hot(load=50, above=10) and not suspects.is_hot(load=100, above=10)


def groups(old3, oth3, new3, newo):
    return {("first", "3"): old3, ("first", "other"): oth3, ("second", "3"): new3, ("second", "other"): newo}


def test_washer_alone():
    assert suspects.decide(groups((1, 31), (3, 140), (14, 24), (7, 12))) == "washer"


def test_station_alone():
    assert suspects.decide(groups((14, 31), (2, 140), (11, 24), (0, 12))) == "tool"


def test_both():
    assert suspects.decide(groups((12, 31), (2, 140), (20, 24), (6, 12))) == "both"


def test_a_group_of_fewer_than_five_cannot_tell():
    assert suspects.decide(groups((1, 31), (3, 140), (14, 24), (0, 4))) == "untold"
