import json

import numpy as np
import pytest

from retrievalgate import abtest, feed, review

DEFAULT = {"beside": False, "depth": 100, "days": 28, "smallest": 0.03, "harm": 0.02, "cap": None}


def reviewed(**change):
    r = review.sample(**{**DEFAULT, **change})
    return r, {x["key"]: x for x in r["runs"]}


def test_numpy_ranker_gives_the_answers_of_the_pytorch_ranker():
    np.testing.assert_allclose(feed.ranker(feed.B["probe"]), feed.B["probe_answer"], atol=1e-5)


def test_the_three_readings_pick_three_different_winners():
    r, runs = reviewed()
    logged = {k: v["logged"]["value"] for k, v in runs.items()} | {"production": r["production"]["logged"]["value"]}
    corrected = {k: v["corrected"]["value"] for k, v in runs.items()}
    assert (max(logged, key=logged.get), max(corrected, key=corrected.get), r["pick"]) == ("production", "b", "c")
    assert {k: v["verdict"]["answer"] for k, v in runs.items()} == {"a": "stop", "b": "stop", "c": "test", "d": "test"}


def test_beside_production_the_slot_goes_to_another_run_and_one_waits():
    r, runs = reviewed(beside=True)
    assert r["pick"] == "d"
    assert runs["b"]["verdict"]["answer"] == "wait" and runs["b"]["verdict"]["days_needed"] > 28


def test_the_replay_holds_the_true_lift_as_often_as_the_page_says():
    held = [run["lift"]["low"] <= abtest.endless(key, beside, 100) <= run["lift"]["high"]
            for beside in (False, True) for key, run in reviewed(beside=beside)[1].items()]
    assert sum(held) >= 7  # Run C beside production is one of the misses
    measured = json.loads((feed.DATA / "coverage.json").read_text())
    assert 0.9 < measured["held"] / measured["readings"] < 0.95


def test_the_swap_explains_the_change_in_saves():
    r, runs = reviewed()
    for run in runs.values():
        per_session = (run["put_in"] - run["taken_out"]) / 100 * run["swapped"]
        assert run["saves"] - r["production"]["saves"] == pytest.approx(per_session)


def test_slices_add_up():
    _, runs = reviewed()
    fresh, older, few, many = runs["b"]["slices"]
    assert fresh["saves"] + older["saves"] == pytest.approx(runs["b"]["saves"] * 100)
    assert few["saves"] + many["saves"] == pytest.approx(runs["b"]["saves"] * 100)


def test_beside_production_no_post_gets_two_slots():
    slots = feed.serve("d", True, 100)[1]
    assert (np.diff(np.sort(slots, 1), axis=1) > 0).all()


def test_ab_test_repeats_with_its_seed_and_finds_the_true_lift_on_average():
    a, b = (abtest.run_test("d", False, 100, 0.03, 5) for _ in range(2))
    assert a == b
    lifts = [abtest.run_test("d", False, 100, 0.03, s)["lift"].value for s in range(40)]
    assert np.mean(lifts) == pytest.approx(abtest.endless("d", False, 100), abs=0.01)


def test_people_per_arm_worked_out_by_hand():
    # One slot, chance 0.5, everybody alike, 4 days: mean 2, spread 1. 2 * 2.8016^2 * 1 / (0.1 * 2)^2 = 392.4
    assert abtest.people_per_arm(np.full((10, 1), 0.5), 4, 0.1) == 393


def test_a_test_that_is_too_small_for_the_lift_says_how_many_people_it_needed():
    small, fair = (abtest.run_test("d", False, 100, s, 5) for s in (0.005, 0.03))
    assert small["people"] == 40_000 < small["needed"]
    assert fair["people"] == fair["needed"]


def test_the_pick_is_held_against_the_other_ready_runs_on_the_same_saves():
    r, runs = reviewed()
    (rival,) = r["rivals"]
    assert rival["key"] == "d"
    assert rival["gap"]["value"] == pytest.approx(runs["c"]["lift"]["value"] - runs["d"]["lift"]["value"])
    assert rival["gap"]["low"] < 0 < rival["gap"]["high"]   # the log does not separate C from D
    assert reviewed(days=3)[0]["rivals"] == []


def test_the_ranker_drops_nearly_all_fresh_posts():
    b = reviewed()[1]["b"]
    slots = feed.serve("b", False, 100)[1]
    assert b["fresh_slots"] == sum(bool(feed.B["fresh"][post]) for post in slots.ravel()) / slots.size < 0.01
    assert b["slices"][0]["found"] > 0.1
