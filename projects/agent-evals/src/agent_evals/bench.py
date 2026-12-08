"""Run agent configs over the suite and aggregate the scores."""

import itertools
from dataclasses import dataclass

from agent_evals import llm
from agent_evals.agent import Trajectory, run_task
from agent_evals.metrics import (
    cost_usd,
    diff_rows,
    pass_hat,
    trajectory_metrics,
)
from agent_evals.suite import BY_ID, TASKS, Task, check

PLANNERS = ("rule", "llm")
MAX_STEPS_CHOICES = (2, 4, 8)
DESCRIPTIONS = ("terse", "rich")
MAX_CONFIGS = 24
MAX_K = 10
LIVE_RUN_CAP = 24
SORTS = ("pass_k", "success_rate", "traj_f1", "cost", "latency")


@dataclass(frozen=True)
class Config:
    planner: str = "rule"
    max_steps: int = 4
    descriptions: str = "rich"

    def key(self) -> str:
        return f"{self.planner}|steps{self.max_steps}|{self.descriptions}"


def default_configs() -> list[Config]:
    return [Config(p, s, d) for p, s, d in itertools.product(
        PLANNERS, MAX_STEPS_CHOICES, DESCRIPTIONS)]


def select_tasks(task_ids: list[str] | None) -> list[Task]:
    if not task_ids:
        return list(TASKS)
    unknown = [t for t in task_ids if t not in BY_ID]
    if unknown:
        raise ValueError(f"unknown task ids: {', '.join(unknown[:5])}")
    return [BY_ID[t] for t in dict.fromkeys(task_ids)]


def live_runs(configs: list[Config], tasks: list[Task], k: int, use_llm: bool,
              provider: str | None) -> int:
    if not use_llm or llm.resolve_order(provider)[0] == "offline":
        return 0
    return sum(c.planner == "llm" for c in configs) * len(tasks) * k


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _p95(xs: list[float]) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    return s[min(len(s) - 1, int(0.95 * len(s)))]


def _score(task: Task, traj: Trajectory) -> dict:
    ok = check(task, traj.answer)
    m = trajectory_metrics(task.gold, traj.calls)
    return {
        "success": ok, **m, "stop": traj.stop,
        "tokens_in": traj.tokens_in, "tokens_out": traj.tokens_out,
        "cost_usd": cost_usd(traj.tokens_in, traj.tokens_out),
        "latency_ms": traj.latency_ms,
    }


def _trajectory_out(task: Task, traj: Trajectory, score: dict) -> dict:
    return {
        "question": task.question, "answer": traj.answer, "success": score["success"],
        "stop": traj.stop, "planner": traj.planner.name, "model": traj.planner.model,
        "steps": [{"thought": c.thought, "tool": c.tool, "args": c.args,
                   "observation": c.observation, "ok": c.ok} for c in traj.calls],
        "diff": diff_rows(task.gold, traj.calls),
    }


def run_config(cfg: Config, *, k: int = 5, seed: int = 7,
               task_ids: list[str] | None = None, use_llm: bool = False,
               provider: str | None = "auto", detail: bool = False) -> dict:
    tasks = select_tasks(task_ids)
    per_task, all_scores, planners_used = [], [], set()
    fallbacks: list[str] = []
    for task in tasks:
        scores, shown = [], None
        for i in range(k):
            traj = run_task(task, planner=cfg.planner, max_steps=cfg.max_steps,
                            descriptions=cfg.descriptions, seed=seed, run_index=i,
                            cfg_key=cfg.key(), use_llm=use_llm, provider=provider)
            sc = _score(task, traj)
            scores.append(sc)
            planners_used.add(traj.planner.name)
            fallbacks += [f for f in traj.planner.fallbacks if f not in fallbacks]
            if detail and (shown is None or (shown[1]["success"] and not sc["success"])):
                shown = (traj, sc, i)
        wins = sum(s["success"] for s in scores)
        row = {
            "id": task.id, "category": task.category, "question": task.question,
            "successes": wins, "runs": k, "pass_hat_k": round(pass_hat(wins, k, k), 4),
            "traj_f1": round(_mean([s["traj_f1"] for s in scores]), 4),
            "mean_calls": round(_mean([s["n_calls"] for s in scores]), 3),
            "gold_steps": len(task.gold),
        }
        if detail and shown:
            row["shown_run"] = shown[2]
            row["trajectory"] = _trajectory_out(task, shown[0], shown[1])
            row["gold"] = [{"tool": g.tool, "args": g.args, "observation": g.observation}
                           for g in task.gold]
        per_task.append(row)
        all_scores += scores
    n = len(all_scores)
    successes = sum(s["success"] for s in all_scores)
    total_cost = sum(s["cost_usd"] for s in all_scores)
    cats: dict[str, list[float]] = {}
    for row in per_task:
        cats.setdefault(row["category"], []).append(row["successes"] / row["runs"])
    metrics = {
        "success_rate": round(successes / n, 4) if n else 0.0,
        "pass_k": round(_mean([r["pass_hat_k"] for r in per_task]), 4),
        "traj_f1": round(_mean([s["traj_f1"] for s in all_scores]), 4),
        "failed_calls": round(_mean([s["failed"] for s in all_scores]), 4),
        "redundant_calls": round(_mean([s["redundant"] for s in all_scores]), 4),
        "extra_calls": round(_mean([s["extra"] for s in all_scores]), 4),
        "loop_rate": round(_mean([float(s["loop"]) for s in all_scores]), 4),
        "step_ratio": round(_mean([s["step_ratio"] for s in all_scores]), 4),
        "budget_exhausted": round(_mean([float(s["stop"] == "max_steps")
                                         for s in all_scores]), 4),
    }
    cost = {
        "tokens_in": round(_mean([s["tokens_in"] for s in all_scores]), 1),
        "tokens_out": round(_mean([s["tokens_out"] for s in all_scores]), 1),
        "usd_per_run": round(total_cost / n, 7) if n else 0.0,
        "usd_per_success": round(total_cost / successes, 7) if successes else None,
    }
    latency = {"mean_ms": round(_mean([s["latency_ms"] for s in all_scores]), 3),
               "p95_ms": round(_p95([s["latency_ms"] for s in all_scores]), 3)}
    return {
        "key": cfg.key(),
        "config": {"planner": cfg.planner, "max_steps": cfg.max_steps,
                   "descriptions": cfg.descriptions},
        "k": k, "seed": seed, "n_tasks": len(tasks), "n_runs": n,
        "planner_used": sorted(planners_used), "fallbacks": fallbacks,
        "metrics": metrics, "cost": cost, "latency": latency,
        "by_category": {c: round(_mean(v), 4) for c, v in sorted(cats.items())},
        "per_task": per_task,
    }


def _sort_value(r: dict, sort_by: str) -> float:
    if sort_by == "cost":
        return -r["cost"]["usd_per_run"]
    if sort_by == "latency":
        return -r["latency"]["mean_ms"]
    return r["metrics"][sort_by]


def leaderboard(results: list[dict], sort_by: str = "pass_k") -> list[dict]:
    ordered = sorted(results, key=lambda r: (
        -_sort_value(r, sort_by), -r["metrics"]["pass_k"],
        r["cost"]["usd_per_run"], r["key"]))
    return [{"rank": i, **{k: v for k, v in r.items() if k != "per_task"}}
            for i, r in enumerate(ordered, 1)]


def compare(configs: list[Config], *, k: int = 5, seed: int = 7,
            task_ids: list[str] | None = None, use_llm: bool = False,
            provider: str | None = "auto", sort_by: str = "pass_k") -> list[dict]:
    results = [run_config(c, k=k, seed=seed, task_ids=task_ids, use_llm=use_llm,
                          provider=provider) for c in configs]
    return leaderboard(results, sort_by)
