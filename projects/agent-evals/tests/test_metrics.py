"""Hand-computed metric checks on toy trajectories."""

import pytest

from agent_evals.metrics import (
    classify,
    cost_usd,
    diff_rows,
    has_loop,
    pass_hat,
    trajectory_metrics,
)
from agent_evals.planners import Call
from agent_evals.suite import GoldStep

GOLD = (
    GoldStep("search", {"query": "a"}, "fact 5"),
    GoldStep("calculator", {"expression": "5*2"}, "10"),
)


def call(tool, args, obs, ok=True):
    return Call("", tool, args, obs, ok)


PERFECT = [call("search", {"query": "a"}, "fact 5"),
           call("calculator", {"expression": "5*2"}, "10")]


def test_perfect_trajectory():
    m = trajectory_metrics(GOLD, PERFECT)
    assert (m["matched"], m["failed"], m["redundant"], m["extra"]) == (2, 0, 0, 0)
    assert m["precision"] == m["recall"] == m["traj_f1"] == m["step_ratio"] == 1.0


def test_one_failed_one_extra_trajectory():
    # 4 calls, 2 matched: precision 2/4, recall 2/2, F1 = 2*.5*1/1.5 = 0.6667
    calls = [call("convert", {"value": 1}, "error: x", ok=False),
             call("search", {"query": "a"}, "fact 5"),
             call("search", {"query": "b"}, "other"),
             call("calculator", {"expression": "5*2"}, "10")]
    m = trajectory_metrics(GOLD, calls)
    assert (m["failed"], m["extra"], m["redundant"], m["matched"]) == (1, 1, 0, 2)
    assert m["precision"] == 0.5 and m["recall"] == 1.0
    assert m["traj_f1"] == 0.6667 and m["step_ratio"] == 2.0


def test_redundant_call_is_not_matched_twice():
    calls = [PERFECT[0], PERFECT[0], PERFECT[1]]
    assert [lab for lab, _ in classify(GOLD, calls)] == [
        "matched", "redundant", "matched"]
    m = trajectory_metrics(GOLD, calls)
    assert m["traj_f1"] == 0.8 and m["step_ratio"] == 1.5


def test_missing_step_and_empty_run():
    m = trajectory_metrics(GOLD, PERFECT[:1])
    assert m["recall"] == 0.5 and m["precision"] == 1.0 and m["traj_f1"] == 0.6667
    z = trajectory_metrics(GOLD, [])
    assert z["traj_f1"] == 0.0 and z["step_ratio"] == 0.0


def test_match_is_by_observation_not_argument_spelling():
    calls = [PERFECT[0], call("calculator", {"expression": "10"}, "10")]
    assert trajectory_metrics(GOLD, calls)["matched"] == 2


def test_loop_needs_three_identical_calls():
    c = call("search", {"query": "a"}, "x")
    assert not has_loop([c, c])
    assert has_loop([c, c, call("search", {"query": "b"}, "y"), c])


def test_diff_rows_order_and_status():
    calls = [call("calculator", {"expression": "5*2"}, "10"),
             call("search", {"query": "z"}, "junk")]
    rows = diff_rows(GOLD, calls)
    assert [r["status"] for r in rows] == ["missing", "matched", "extra", ]
    assert rows[0]["gold"]["tool"] == "search" and rows[0]["actual"] is None
    assert rows[1]["gold"]["tool"] == "calculator"
    assert rows[2]["gold"] is None


def test_diff_rows_trailing_missing():
    rows = diff_rows(GOLD, PERFECT[:1])
    assert [r["status"] for r in rows] == ["matched", "missing"]


def test_pass_hat_hand_values():
    assert pass_hat(5, 5, 5) == 1.0
    assert pass_hat(4, 5, 5) == 0.0
    assert pass_hat(3, 4, 2) == 0.5       # C(3,2)/C(4,2) = 3/6
    assert pass_hat(2, 4, 1) == 0.5
    assert pass_hat(0, 3, 1) == 0.0
    with pytest.raises(ValueError):
        pass_hat(1, 2, 3)


def test_cost_usd_hand_value():
    # 1000 in at $1/M + 200 out at $5/M = 0.001 + 0.001
    assert cost_usd(1000, 200) == pytest.approx(0.002)
