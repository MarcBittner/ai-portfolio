import math

from abl.stats import cases_needed, compare, mcnemar_exact, paired_bootstrap, wilson


def test_mcnemar_known_values():
    assert math.isclose(mcnemar_exact(10, 2), 0.03857421875)
    assert mcnemar_exact(5, 5) == 1.0
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(0, 8) == mcnemar_exact(8, 0)


def test_wilson_bounds():
    lo, hi = wilson(0, 10)
    assert lo == 0.0 and 0 < hi < 0.4
    lo, hi = wilson(50, 100)
    assert 0.39 < lo < 0.41 and 0.59 < hi < 0.61


def test_bootstrap_is_seeded_and_brackets_difference():
    a = [True] * 40 + [False] * 60
    b = [True] * 70 + [False] * 30
    assert paired_bootstrap(a, b) == paired_bootstrap(a, b)
    lo, hi = paired_bootstrap(a, b)
    assert lo < 0.30 < hi


def test_compare_calls_clear_gap_and_not_small_sample():
    big = compare([False] * 60 + [True] * 40, [True] * 100)
    assert big["verdict"] == "B is better" and big["only_b"] == 60
    small = compare([False, True, True, True, False], [True, True, True, True, True])
    assert small["verdict"] == "no significant difference"


def test_cases_needed_grows_as_gap_shrinks():
    assert cases_needed(0.05, 0.05) is None
    assert cases_needed(0.05, 0.15) < cases_needed(0.05, 0.08)
