"""Real runs: ansible-playbook against eight server processes, judged by a real Prometheus. Each takes a while."""

import pytest

from rollout import lab
from rollout.verdict import verdict


def run(state=None, break_after=None, **changes):
    settings = {"fault": "none", "batch": 4, "drain": 5, "watch": 6, "limit": 5, "minimum": lab.MINIMUM, **changes}
    state = lab.new_fleet() if state is None else state
    result = lab.Run(settings, state, break_after=break_after).execute()
    return result, state


def versions(state):
    return [s["release"]["version"] for s in state.values()]


def assert_counts_agree(result):
    assert result["prometheus"] == {"requests": result["requests"], "failed": result["failed"]}


@pytest.fixture(scope="module")
def shipped():
    return run()


def test_a_good_release_reaches_all_servers_without_a_failed_request(shipped):
    result, state = shipped
    assert versions(state) == ["2.4"] * 8
    assert result["failed"] == 0 and result["failure"] is None
    assert result["serving_low"] >= lab.MINIMUM
    assert_counts_agree(result)


def test_running_it_again_changes_nothing(shipped):
    again, _ = run(state=shipped[1])
    assert again["changed"] == 0 and again["rolled_back"] == 0
    assert verdict(again)["headline"].startswith("Nothing changed")


def test_a_healthy_server_with_failing_orders_is_stopped_and_rolled_back():
    result, state = run(fault="orders", batch=2)
    assert result["failure"]["kind"] == "fail" and result["failure"]["batch"] == 1
    assert "NewVersionErrorRate" in result["failure"]["alerts"]
    assert result["rolled_back"] == 2 and versions(state) == ["2.3"] * 8
    assert all(s["serving"] for s in state.values())
    assert result["failed"] > 0 and result["serving_low"] >= lab.MINIMUM
    assert "payment step failed" in result["log_line"]
    assert_counts_agree(result)


def test_too_little_traffic_is_not_called_a_pass():
    result, state = run(batch=1, watch=3)
    assert result["failure"]["kind"] == "not_enough"
    assert "not enough traffic to tell" in verdict(result)["headline"]
    assert versions(state) == ["2.3"] * 8


def test_a_crash_at_start_fails_the_health_check_and_costs_no_request():
    result, state = run(fault="crash")
    assert result["failure"]["kind"] == "health" and result["rolled_back"] == 4
    assert result["failed"] == 0 and versions(state) == ["2.3"] * 8
    assert "price table" in result["log_line"]
    assert result["serving_low"] >= lab.MINIMUM


def test_a_missing_key_on_two_servers_stops_the_batch_that_holds_them():
    result, state = run(fault="config", batch=2)
    assert result["failure"]["batch"] == 3 and result["rolled_back"] == 6
    assert versions(state) == ["2.3"] * 8
    assert "PAYMENT_URL" in result["log_line"]


def test_a_short_watch_misses_the_slow_leak_and_says_so():
    result, _ = run(fault="leak", watch=3)
    assert result["failure"] is None
    assert result["after_alerts"] == ["MemoryGrowing"]
    assert "too short" in verdict(result)["headline"]


def test_a_long_watch_catches_the_slow_leak():
    result, state = run(fault="leak", watch=15, batch=2)
    assert result["failure"]["alerts"] == ["MemoryGrowing"]
    assert versions(state) == ["2.3"] * 8


def test_without_draining_requests_in_flight_are_lost():
    result, _ = run(drain=0)
    assert result["failed"] > 0
    assert "drain" in verdict(result)["detail"]
    assert_counts_agree(result)


def test_the_next_run_repairs_a_run_that_was_broken_off():
    broken, state = run(break_after="Stop the server")
    assert broken["broken_off"]
    assert not lab.consistent(state)
    repaired, state = run(state=state)
    assert repaired["repaired"] >= 1
    assert versions(state) == ["2.4"] * 8 and all(s["serving"] for s in state.values())
    assert repaired["serving_low"] >= lab.MINIMUM


def test_rollback_alone_restores_a_mixed_fleet():
    state = lab.new_fleet()
    state["web1"] = {"release": {"version": "2.4", "fault": "none"}, "serving": True}
    state["web2"] = {"release": {"version": "2.4", "fault": "crash"}, "serving": False}
    result, state = run(state=state)
    assert result["repaired"] == 2


def test_the_playbook_refuses_to_go_below_the_minimum_serving():
    result, state = run(batch=2, minimum=7)
    assert result["failure"]["task"].endswith("Keep the minimum number of servers serving")
    assert result["changed"] == 0 and result["serving_low"] == 8
    assert versions(state) == ["2.3"] * 8
