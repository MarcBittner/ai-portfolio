"""The comparison: late readings, like with like, and when to say nothing."""

from datetime import timedelta

import pytest

from heatcheck import compare
from heatcheck.fleet import NEW, OLD, Plan, fleet

MIN_CARS = compare.params()["min_cars"]


@pytest.fixture(scope="module")
def results(story):
    readings, updates = story
    return {h: compare.compare(compare.load(readings, updates, h), MIN_CARS) for h in (1, 24, 72)}


def model(result, name):
    return next(m for m in result["models"] if m["model"] == name)


def test_a_short_wait_makes_model_b_look_healthy(results):
    assert model(results[1], "B")["answer"] == "no rise"
    for hours in (24, 72):
        b = model(results[hours], "B")
        assert (b["answer"], b["condition"]) == ("warmer", "when fast charging")
    assert model(results[72], "B")["difference"] > model(results[1], "B")["difference"] + 1
    assert results[72]["sentence"].startswith("Model B runs ")
    assert results[72]["sentence"].endswith("The other three show no rise above the limit.")
    assert results[1]["sentence"].startswith("No model ")


def test_model_c_looks_bad_only_because_of_the_weather(results):
    c = model(results[72], "C")
    assert c["answer"] == "no rise"
    assert c["raw"] > 1.5
    assert abs(c["difference"]) < 0.8
    assert c["weather"] > 0.7 * c["raw"]


def test_too_few_cars_is_cannot_tell_and_never_no_rise():
    readings, updates = fleet({"A": Plan(cars=25)}, 3)
    got = compare.compare(compare.load(readings, updates, 72), MIN_CARS)
    assert got["models"][0]["answer"] == "cannot tell"


def test_the_range_comes_from_drawing_cars_and_repeats(story, results):
    b = model(results[72], "B")
    assert b["low"] < b["difference"] < b["high"]
    again = compare.compare(compare.load(*story, 72), MIN_CARS)
    assert model(again, "B")["low"] == b["low"]


def test_a_car_that_never_reports_after_the_update_is_counted_and_not_a_comparison_car(story, results):
    readings, updates = story
    after = {r["vin"] for r in readings if r["software"] == NEW}
    silent = [u for u in updates if u["vin"] not in after]
    assert results[72]["never_reported"] == len(silent) > 0
    con = compare.load(readings, updates, 72)
    compare.compare(con, MIN_CARS)
    keys = {compare.car_key(u["vin"]) for u in silent}
    assert not keys & {r[0] for r in con.execute("select distinct car_key from old_cars").fetchall()}


def test_a_car_that_changes_version_in_the_middle_of_a_day_counts_on_both_sides(story):
    readings, _ = story
    seen = {}
    for r in readings:
        seen.setdefault((r["vin"], r["driven_at"].date()), set()).add(r["software"])
    assert any(v == {OLD, NEW} for v in seen.values())


def test_the_plain_rule_keeps_what_arrived_within_the_wait(story):
    readings, updates = story
    con = compare.load(readings, updates, 1)
    longest = con.execute("select max(arrived_at - driven_at) from readings").fetchone()[0]
    assert longest <= timedelta(hours=1)
    assert con.execute("select count(*) = count(distinct reading_id) from readings").fetchone()[0]
