import pytest

from agent_evals.agent import run_task
from agent_evals.bench import (
    Config,
    compare,
    default_configs,
    leaderboard,
    run_config,
    select_tasks,
)
from agent_evals.suite import BY_ID

RULE_FAILS = {"t10", "t23", "t25", "t28", "t29", "t30"}


def test_rule_planner_solves_exactly_the_documented_tasks():
    r = run_config(Config("rule", 4, "rich"), k=1)
    failed = {t["id"] for t in r["per_task"] if t["successes"] == 0}
    assert failed == RULE_FAILS
    assert r["metrics"]["success_rate"] == 0.8
    assert r["planner_used"] == ["rule"]


def test_rule_planner_follows_gold_path_on_solved_tasks():
    r = run_config(Config("rule", 4, "rich"), k=1)
    for t in r["per_task"]:
        if t["id"] not in RULE_FAILS:
            assert t["traj_f1"] == 1.0 and t["mean_calls"] == t["gold_steps"]


def test_budget_exhaustion_is_reported():
    t = BY_ID["t25"]
    traj = run_task(t, planner="llm", max_steps=1, descriptions="rich", seed=1,
                    run_index=0, cfg_key="x")
    assert traj.stop == "max_steps" and len(traj.calls) <= 1


def test_runs_are_seed_deterministic():
    cfg = Config("llm", 4, "terse")
    a = run_config(cfg, k=3, seed=11)
    b = run_config(cfg, k=3, seed=11)
    c = run_config(cfg, k=3, seed=12)
    strip = [r["metrics"] for r in (a, b, c)]
    assert strip[0] == strip[1] and strip[0] != strip[2]
    assert [t["successes"] for t in a["per_task"]] == [t["successes"] for t in
                                                       b["per_task"]]


def test_pass_k_never_exceeds_success_rate():
    for cfg in default_configs():
        m = run_config(cfg, k=4)["metrics"]
        assert m["pass_k"] <= m["success_rate"] + 1e-9


def test_rich_descriptions_cost_more_tokens_but_err_less():
    terse = run_config(Config("llm", 8, "terse"), k=5)
    rich = run_config(Config("llm", 8, "rich"), k=5)
    assert rich["cost"]["tokens_in"] > terse["cost"]["tokens_in"]
    assert rich["metrics"]["success_rate"] > terse["metrics"]["success_rate"]


def test_recorded_default_leaderboard_ranks_are_pinned():
    board = compare(default_configs(), k=5, seed=7)
    assert len(board) == 12
    assert board[0]["key"] == "llm|steps8|rich"
    assert board[-1]["key"] == "llm|steps2|terse"
    assert board[0]["metrics"]["pass_k"] == 0.9
    assert [r["rank"] for r in board] == list(range(1, 13))


def test_leaderboard_sort_by_cost_puts_cheapest_first():
    results = [run_config(c, k=2) for c in default_configs()]
    board = leaderboard(results, "cost")
    costs = [r["cost"]["usd_per_run"] for r in board]
    assert costs == sorted(costs)


def test_detail_includes_diff_and_prefers_a_failing_run():
    r = run_config(Config("rule", 4, "rich"), k=2, task_ids=["t10", "t01"], detail=True)
    by = {t["id"]: t for t in r["per_task"]}
    assert by["t10"]["trajectory"]["success"] is False
    assert by["t10"]["trajectory"]["diff"][0]["status"] in ("extra", "missing")
    assert by["t01"]["trajectory"]["success"] is True
    assert all(row["status"] == "matched" for row in by["t01"]["trajectory"]["diff"])


def test_select_tasks_validates():
    assert len(select_tasks(None)) == 30
    assert [t.id for t in select_tasks(["t02", "t02", "t01"])] == ["t02", "t01"]
    with pytest.raises(ValueError):
        select_tasks(["nope"])
