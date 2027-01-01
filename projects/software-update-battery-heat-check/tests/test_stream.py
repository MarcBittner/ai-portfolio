"""The real Spark job: what it may lose, what it must not."""

from datetime import timedelta

import duckdb
import pytest

from heatcheck.fleet import NOW


def output(small, hours):
    glob = str(small["root"] / f"wait{hours}" / "*.parquet")
    return duckdb.sql(f"select * from '{glob}'")


def kept_ids(small, hours):
    return [r[0] for r in output(small, hours).project("reading_id").fetchall()]


@pytest.mark.parametrize("hours", [1, 72])
def test_the_parts_add_up_to_what_arrived(small, hours):
    r = small["runs"][hours]
    assert r["received"] == len(small["readings"])
    assert r["received"] == r["sent_twice"] + r["wrong_clock"] + r["too_late"] + r["used"]
    assert r["used"] == len(kept_ids(small, hours))


@pytest.mark.parametrize("hours", [1, 72])
def test_nothing_that_came_within_the_wait_is_lost(small, hours):
    limit = timedelta(hours=hours) - timedelta(minutes=10)  # a car clock may run a few minutes fast
    within = {r["reading_id"] for r in small["readings"]
              if r["kind"] != "wrong clock" and r["arrived_at"] - r["driven_at"] <= limit}
    assert within <= set(kept_ids(small, hours))


def test_a_reading_sent_twice_is_used_once_and_equal_values_are_both_used(small):
    ids = kept_ids(small, 72)
    assert len(ids) == len(set(ids))
    assert any(r["kind"] == "sent twice" for r in small["readings"])
    equal = [r for r in small["readings"] if r["kind"] == "equal values"
             and r["arrived_at"] - r["driven_at"] < timedelta(hours=1)]
    assert equal and {r["reading_id"] for r in equal} <= set(ids)


def test_a_clock_years_ahead_is_set_aside_before_the_watermark(small):
    wrong = [r for r in small["readings"] if r["kind"] == "wrong clock"]
    assert wrong
    for hours in (1, 72):
        assert small["runs"][hours]["wrong_clock"] >= len(wrong)
        assert output(small, hours).aggregate("max(driven_at)").fetchone()[0] <= NOW
        # If one had moved the watermark three years ahead, almost everything after it would be gone.
        assert small["runs"][hours]["used"] > 0.7 * len(small["readings"])


def test_a_clock_a_few_minutes_ahead_is_kept(small):
    ahead = {r["reading_id"] for r in small["readings"]
             if r["kind"] == "drive" and r["driven_at"] > r["arrived_at"]}
    assert ahead and ahead <= set(kept_ids(small, 72))


def test_waiting_longer_costs_memory_and_time_and_saves_readings(small):
    short, long = small["runs"][1], small["runs"][72]
    assert short["too_late"] > long["too_late"]
    assert short["remembered"] < long["remembered"]
    assert short["friday_final_at"] < long["friday_final_at"]


@pytest.mark.parametrize("hours", [1, 72])
def test_the_finished_files_hold_no_vehicle_number_and_no_position(small, hours):
    rows = output(small, hours)
    assert not {"vin", "latitude", "longitude"} & {c.lower() for c in rows.columns}
    text = str(rows.fetchall())
    assert "MADEUP" not in text
    assert not any(str(r["latitude"]) in text and str(r["longitude"]) in text for r in small["readings"][:200])
