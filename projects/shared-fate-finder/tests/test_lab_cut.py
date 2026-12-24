"""Moving the paths under load, and what happens when something dies."""

import os
import signal
import time


def test_only_one_thing_runs_at_a_time(lab):
    lab.settle(30)
    assert lab.post("break", area="signin").status_code == 200
    refused = lab.post("grid")
    assert refused.status_code == 409 and "Test runs" in refused.json()["detail"]
    lab.settle(40)


def test_ten_cuts_under_load_fail_no_request(lab):
    old = set(lab.processes("lab-w"))
    for _ in range(10):
        move = lab.run("cut")["move"]
        assert (move["failed"], move["layout"]) == (0, "slices") and move["sent"] > 20
        assert move["most_processes"] == 5
        assert len(lab.processes("lab-w")) == 4 and lab.connections() == 20
        assert lab.run("put-back")["move"]["failed"] == 0
    assert not old & set(lab.processes("lab-w"))


def test_a_slice_that_never_gets_healthy_changes_nothing(lab):
    old = set(lab.processes("lab-w"))
    state = lab.run("cut", unhealthy=True)
    assert state["layout"] == "one" and "did not get healthy" in state["error"]
    assert state["move"]["failed"] == 0
    assert set(lab.processes("lab-w")) == old


def test_a_process_killed_during_a_break_is_replaced(lab):
    lab.settle(30)
    victim = lab.processes("lab-w")[0]
    assert lab.post("break", area="claims").status_code == 200
    time.sleep(4)
    os.kill(victim, signal.SIGKILL)
    state = lab.settle(60)
    assert not state["error"] and state["last"]["recovered_in"] < 30
    assert len(lab.processes("lab-w")) == 4 and victim not in lab.processes("lab-w")
    assert lab.connections() == 20


def test_a_killed_router_comes_back_with_its_table(lab):
    lab.settle(30)
    os.kill(lab.processes("lab-router")[0], signal.SIGKILL)
    time.sleep(2)
    assert lab.run("cut")["move"]["failed"] == 0
    assert lab.run("reset")["layout"] == "one"


def test_the_rush_is_measured_in_both_layouts_and_the_layout_is_put_back(lab):
    state = lab.run("rush", area="payouts", within=90)
    one, slices = state["costs"]["one"], state["costs"]["slices"]
    assert (one["processes"], slices["processes"]) == (4, 1)
    assert min(one["boxes"]["payouts"]["sent"], slices["boxes"]["payouts"]["sent"]) > 500
    assert state["layout"] == "one"
