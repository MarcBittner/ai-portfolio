from datetime import date

import pytest

from rightsizing.evidence import compare, newcombe, review_hours
from rightsizing.schema import Group, Hours, Policy, Setup

POLICY = Policy(overall_margin=2, group_margin=3, guardrail_margin=1, signoff_days=(180, 365, 365), hours=Hours(
    first=(60, 24, 4), model=(60, 24, 4), precision=(24, 8, 2), context=(12, 6, 1), gpu=(4, 2, 0), cache=(2, 1, 0),
    renewal=(8, 4, 0)))
TODAY = date(2026, 3, 2)


def g(passed, total, name="Spanish"):
    return Group(name=name, passed=passed, total=total)


def test_interval_matches_the_published_example():
    # Newcombe 1998, method 10, 56/70 against 48/80 at two-sided 95%
    low, high = newcombe(56, 70, 48, 80, z=1.959964)
    assert (round(low, 4), round(high, 4)) == (0.0524, 0.3339)


def test_three_answers_not_two():
    assert compare(g(1800, 2000), g(1796, 2000), 3).verdict == "holds"
    worse = compare(g(360, 400), g(324, 400), 3)  # 90% to 81%: the whole range is below -3
    assert worse.verdict == "worse" and worse.high < -3
    thin = compare(g(135, 150), g(134, 150), 3)  # almost no change, but 150 cases cannot show it
    assert thin.verdict == "unclear" and thin.more_cases > 0


def test_the_extra_cases_asked_for_are_enough_and_not_padded():
    c = compare(g(135, 150), g(134, 150), 3)
    n = 150 + c.more_cases
    assert compare(g(round(.9 * n), n), g(round(134 / 150 * n), n), 3).verdict == "holds"
    m = 150 + round(c.more_cases * 0.8)
    assert compare(g(round(.9 * m), m), g(round(134 / 150 * m), m), 3).verdict == "unclear"


def test_a_drop_beyond_the_margin_is_not_rescued_by_asking_for_more_cases():
    c = compare(g(45, 50), g(42, 50), 3)  # 6 points down on 50 cases
    assert c.verdict == "unclear" and c.more_cases is None


def setup(**kw):
    return Setup(**{"model": "big", "precision": "fp16", "gpu": "H100", "context": 8000, **kw})


@pytest.mark.parametrize("change, tier, hours", [
    ({"gpu": "L40S"}, 1, 4), ({"cache": True}, 2, 1), ({"precision": "fp8"}, 1, 24),
    ({"precision": "fp8", "gpu": "L40S"}, 1, 24), ({"model": "small", "precision": "fp8"}, 2, 24), ({}, 1, 0)])
def test_hours_follow_the_largest_change(change, tier, hours):
    ref = setup(signed_on=date(2026, 1, 5))
    s = ref if not change else setup(**change)
    assert review_hours(ref, s, tier, POLICY, TODAY)[0] == hours


def test_an_old_sign_off_has_to_be_renewed_and_a_missing_one_is_a_first_review():
    old = setup(signed_on=date(2025, 8, 1))  # 213 days
    assert review_hours(old, old, 1, POLICY, TODAY)[0] == 8
    assert review_hours(old, old, 2, POLICY, TODAY)[0] == 0
    assert review_hours(old, setup(cache=True), 1, POLICY, TODAY)[0] == 8
    new = setup()
    assert review_hours(new, new, 1, POLICY, TODAY)[0] == 60
    assert review_hours(new, setup(precision="int4"), 1, POLICY, TODAY)[0] == 60


def test_a_setup_signed_off_on_its_own_needs_nothing_more():
    assert review_hours(setup(), setup(precision="fp8", signed_on=date(2026, 2, 1)), 1, POLICY, TODAY)[0] == 0


def test_a_sign_off_dated_after_the_review_does_not_count():
    s = setup(signed_on=date(2026, 6, 1))
    assert review_hours(s, s, 1, POLICY, TODAY)[0] == 60
