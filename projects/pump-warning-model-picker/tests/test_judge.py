import numpy as np

from pumppick import judge


def model(key, order, seen, lo, hi, alarms=2.0, ms=0.5):
    return {"key": key, "order": order, "seen": seen, "seen_lo": lo, "seen_hi": hi,
            "alarms": alarms, "ms": ms}


def limits(alarms=3, seen=6, ms=5.0):
    return {"alarms": alarms, "seen": seen, "ms": ms}


def test_range_for_few_failures_is_wide():
    lo, hi = judge.wilson(7, 10)
    assert 0.38 < lo < 0.42 and 0.88 < hi < 0.90


def test_overlapping_ranges_are_a_tie_and_the_simpler_model_wins():
    table = {3: [model("simple", 0, 7.0, 5.0, 8.5), model("fancy", 1, 8.0, 6.0, 9.2)]}
    out = judge.decide(table, limits())
    assert out["pick"] == "simple"
    assert out["tie"] == ["simple", "fancy"]


def test_a_clearly_better_model_wins_over_a_simpler_one():
    table = {3: [model("simple", 0, 6.0, 5.0, 6.9), model("fancy", 1, 9.0, 8.0, 9.6)]}
    out = judge.decide(table, limits())
    assert out["pick"] == "fancy" and out["tie"] == []


def test_a_model_that_misses_a_limit_cannot_win():
    table = {3: [model("simple", 0, 7.0, 5.0, 8.5, ms=9.0), model("fancy", 1, 8.0, 6.0, 9.2)]}
    assert judge.decide(table, limits())["pick"] == "fancy"
    assert judge.misses(table[3][0], limits()) == ["ms"]


def test_none_meets_all_and_each_single_limit_says_how_far_it_must_give():
    table = {
        3: [model("a", 0, 6.4, 5, 8, alarms=2.5, ms=0.5), model("b", 1, 8.2, 7, 9, 2.8, ms=4.0)],
        4: [model("a", 0, 7.1, 5, 8, alarms=3.9, ms=0.5), model("b", 1, 8.6, 7, 9, 3.9, ms=4.0)],
        5: [model("a", 0, 9.1, 8, 10, alarms=4.8, ms=0.5), model("b", 1, 9.3, 8, 10, 4.9, ms=4.0)],
    }
    out = judge.decide(table, limits(alarms=3, seen=9, ms=1.0))
    assert out["pick"] is None
    gives = {g["limit"]: g["to"] for g in out["gives"]}
    assert gives == {"alarms": 5, "seen": 6}
    out = judge.decide(table, limits(alarms=3, seen=8, ms=1.0))
    assert {g["limit"]: g["to"] for g in out["gives"]} == {"alarms": 5, "seen": 6, "ms": 4.0}


def test_when_no_single_limit_is_enough_it_says_so():
    table = {3: [model("a", 0, 0.0, 0, 2, ms=9.0)]}
    out = judge.decide(table, limits(seen=9, ms=1.0))
    assert out["pick"] is None and out["gives"] == []


def test_threshold_keeps_false_alarms_inside_the_limit_on_its_own_part():
    rng = np.random.default_rng(1)
    score = rng.random(2000)
    quiet = rng.random(2000) > 0.05
    for limit in (1, 3, 10):
        t = judge.threshold_for(score, quiet, pump_weeks=280, fleet=40, limit=limit)
        alarms = ((score >= t) & quiet).sum() / 280 * 40
        assert alarms <= limit
        assert alarms > limit - 0.5


def test_a_failure_counts_as_seen_only_with_a_warning_before_it():
    pump = np.array([1] * 6)
    day = np.arange(6)
    fails = [(1, 5)]
    assert judge.seen_failures(np.array([0, 0, 1, 0, 0, 0], bool), pump, day, fails) == 1
    assert judge.seen_failures(np.array([0, 1, 0, 0, 0, 1], bool), pump, day, fails) == 0
