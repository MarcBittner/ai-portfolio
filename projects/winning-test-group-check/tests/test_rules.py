import math

import numpy as np
import pytest
from helpers import by_key, exact_counts

from groupcheck.check import check, users_needed, verdict
from groupcheck.shape import GROUPS, members
from groupcheck.synth import draw_counts, make_test

TABLET = ("phone", "tablet")
ANDROID = ("phone", "android")
SPANISH = ("language", "es")
FRENCH = ("language", "fr")
OLDER = ("app_age", "older")


@pytest.mark.parametrize("limit, by_hand", [(0.05, 54_000), (0.10, 12_800), (0.15, 5_400)])
def test_users_needed_matches_the_hand_calculation(limit, by_hand):
    assert users_needed(0.08, limit) == pytest.approx(by_hand, rel=0.01)


def test_three_answers_at_the_limit_itself():
    assert verdict(p_harm=0.5, low=-0.10, limit=0.10) == "release"
    assert verdict(p_harm=0.5, low=-0.10 - 1e-9, limit=0.10) == "wait"
    assert verdict(p_harm=0.05, low=-0.2, limit=0.10) == "wait"
    assert verdict(p_harm=0.049, low=-0.2, limit=0.10) == "stop"


def test_harm_wins_over_cleared():
    assert verdict(p_harm=0.001, low=-0.05, limit=0.10) == "stop"


def test_large_group_with_a_small_certain_loss_is_stopped_and_says_why():
    current = ("app_age", "current")
    group = by_key(check(exact_counts(users=4_000_000, effects=[(current, -0.04)]), 0.10))[current]
    assert group["verdict"] == "stop"
    assert "within the agreed limit" in group["note"]


def test_small_group_down_by_luck_is_neither_stopped_nor_released():
    group = by_key(check(exact_counts(effects=[(TABLET, -0.06)]), 0.10))[TABLET]
    assert group["verdict"] == "wait"
    assert group["days_more"] > 0 and group["days_more"] % 7 == 0


def test_large_group_with_no_change_is_released():
    assert by_key(check(exact_counts(effects=[(OLDER, 0.0)]), 0.10))[OLDER]["verdict"] == "release"


def test_group_missing_users_in_one_version_gets_no_answer():
    counts = exact_counts()
    rows = members(FRENCH)
    counts[rows, 2] = (counts[rows, 2] * 0.9).astype(int)
    counts[rows, 3] = (counts[rows, 3] * 0.9).astype(int)
    group = by_key(check(counts, 0.10))[FRENCH]
    assert group["verdict"] == "nofit"
    assert group["change"] is None and group["days_more"] is None
    assert "counts do not fit" in group["note"].lower()


def test_total_split_that_does_not_fit_answers_nothing():
    counts = exact_counts()
    counts[:, 2] = (counts[:, 2] * 0.9).astype(int)
    result = check(counts, 0.10)
    assert result["total"]["split_ok"] is False
    assert {g["verdict"] for g in result["groups"]} == {"nofit"}
    assert "do not fit" in result["headline"]


def test_group_of_ten_users_waits_without_breaking():
    counts = exact_counts()
    rows = members(TABLET)
    counts[rows] = 0
    counts[rows[0]] = [5, 1, 5, 0]
    group = by_key(check(counts, 0.10))[TABLET]
    assert group["verdict"] == "wait"
    assert "more than a year" in group["answer"]


def test_no_trial_in_the_new_version_is_harm():
    counts = exact_counts()
    counts[members(TABLET), 3] = 0
    assert by_key(check(counts, 0.10))[TABLET]["verdict"] == "stop"


def test_no_trial_in_the_old_version_has_no_change_to_show():
    counts = exact_counts()
    counts[members(TABLET), 1] = 0
    group = by_key(check(counts, 0.10))[TABLET]
    assert group["verdict"] == "wait" and group["change"] is None


def test_spanish_carries_the_loss_that_android_seems_to_have():
    result = check(exact_counts(effects=[(SPANISH, -0.25)]), 0.10)
    groups = by_key(result)
    assert groups[SPANISH]["verdict"] == "stop"
    assert groups[ANDROID]["verdict"] == "release"
    assert any("only because most Spanish speakers use it" in n for n in result["notes"])


def test_two_groups_that_are_the_same_people_are_both_stopped():
    counts = exact_counts()
    spanish, android = set(members(SPANISH)), set(members(ANDROID))
    for row in spanish - android:
        counts[row] = 0
    for row in spanish & android:
        counts[row, 3] = int(counts[row, 3] * 0.75)
    for row in android - spanish:
        counts[row] = 0
    result = check(counts, 0.10)
    groups = by_key(result)
    assert groups[SPANISH]["verdict"] == groups[ANDROID]["verdict"] == "stop"
    assert any("cannot be told apart" in n for n in result["notes"])


def test_strict_limit_costs_days_and_loose_limit_lets_groups_through():
    counts = exact_counts(gain=0.0)
    five, ten, fifteen = (check(counts, limit) for limit in (0.05, 0.10, 0.15))
    released = [sum(g["verdict"] == "release" for g in r["groups"]) for r in (five, ten, fifteen)]
    assert released[0] < released[1] <= released[2]
    assert five["run_days"] > ten["run_days"] > fifteen["run_days"]


def test_headline_counts_the_groups():
    result = check(exact_counts(effects=[(SPANISH, -0.25), (TABLET, -0.02)]), 0.10)
    assert result["headline"].startswith("Release to ten groups. Stop for Spanish.")
    assert "Keep testing for tablets" in result["headline"]


def test_another_seed_is_another_test_and_the_rules_still_hold():
    first, second = make_test(1), make_test(2)
    assert not np.array_equal(first["counts"], second["counts"])
    for seed in range(20):
        test = make_test(seed)
        result = check(test["counts"], 0.10)
        assert len(result["groups"]) == len(GROUPS)
        for group in result["groups"]:
            assert group["verdict"] in {"release", "stop", "wait", "nofit"}
            if group["verdict"] == "release":
                assert group["low"] >= -0.10 - 1e-9 or group["explained"]
            assert all(v is None or math.isfinite(v) for v in (group["change"], group["low"], group["high"]))


def test_same_seed_gives_the_same_counts():
    rng = lambda: np.random.default_rng(5)
    effects = np.zeros(72)
    assert np.array_equal(draw_counts(rng(), effects), draw_counts(rng(), effects))
