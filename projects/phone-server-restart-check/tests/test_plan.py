import math

import pytest

from restartcheck import fleet, plan
from restartcheck.erlang import blocking


def run(at_once=8, start=2, dc_failure=False, rent=False):
    return plan.check(at_once, start, dc_failure, rent)


def test_fleet_is_24_servers_in_three_data_centers_and_a_cloud_region():
    assert sum(p.servers for p in fleet.PLACES) == 24
    assert [p.data_center for p in fleet.PLACES] == [True, True, True, False]
    assert sum(p.share for p in fleet.PLACES) == pytest.approx(1)
    assert len(fleet.CALLS) == 168


def test_every_server_is_restarted_once_and_never_more_than_asked_at_once():
    r = run(at_once=5)
    names = [s for b in r["batches"] for s in b["servers"]]
    assert len(names) == len(set(names)) == 24
    assert max(len(b["servers"]) for b in r["batches"]) == 5


def test_longer_calls_take_longer_to_empty():
    assert plan.drain_minutes(100, 6) > plan.drain_minutes(100, 3)
    assert plan.drain_minutes(0, 6) == 0
    # the last of n exponential calls has ended with 99 % certainty
    assert (1 - math.exp(-plan.drain_minutes(50, 4) / 4)) ** 50 >= 0.99 - 1e-12


def test_the_evening_plan_is_refused_with_the_first_short_hour():
    r = run(at_once=8, start=2)
    assert not r["safe"]
    short = r["first_short"]
    assert short["hour"] == "Thu 20:00" and short["place"] == "East data center"
    assert short["turned_away"] > 0
    first = next(h for h in r["hours"] if any(not c["ok"] for c in h["places"]))
    assert first["label"] == short["hour"]


def test_a_later_start_is_safe_and_says_when_it_ends():
    r = run(at_once=8, start=3)
    assert r["safe"] and r["first_short"] is None
    assert r["ends"] and r["cost"] == 0
    for h in r["hours"]:
        assert all(c["turned_away"] == 0 or c["ok"] for c in h["places"])


def test_a_lost_data_center_turns_the_safe_plan_down():
    r = run(at_once=8, start=3, dc_failure=True)
    assert not r["safe"]
    assert r["first_short"]["failed"].endswith("data center")


def test_rented_servers_recover_it_and_are_priced_by_the_server_hour():
    r = run(at_once=8, start=3, dc_failure=True, rent=True)
    assert r["safe"]
    assert 0 < r["rented_peak"] <= fleet.RENT_LIMIT
    assert r["server_hours"] == sum(h["rented"] for h in r["hours"])
    assert r["cost"] == pytest.approx(round(r["server_hours"] * fleet.PRICE_PER_HOUR, 2))


def test_renting_cannot_go_past_the_account_limit():
    r = run(at_once=24, start=16, dc_failure=True, rent=True)  # everything out at Fri 10:00
    assert not r["safe"]
    assert r["rented_peak"] == fleet.RENT_LIMIT


def test_a_refused_place_really_is_over_one_call_in_a_thousand():
    r = run(at_once=8, start=2)
    cell = next(c for h in r["hours"] for c in h["places"] if not c["ok"])
    assert blocking(cell["load"], cell["lines"]) > fleet.TARGET
