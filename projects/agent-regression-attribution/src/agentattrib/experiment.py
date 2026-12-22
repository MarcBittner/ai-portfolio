"""Paired experiments, the regression verdict, and one-change-at-a-time attribution."""

from __future__ import annotations

from math import comb

from .harness import BASELINE, FACTORS, Trial, run_trial
from .tasks import TASKS


def run_arm(config: dict, trials: int) -> list[Trial]:
    return [run_trial(task, config, i) for task in TASKS for i in range(trials)]


def summarise(rows: list[Trial]) -> dict:
    by_task: dict[str, list[bool]] = {}
    failures: dict[str, int] = {}
    for r in rows:
        by_task.setdefault(r.task, []).append(r.passed)
        if not r.passed:
            failures[r.failure] = failures.get(r.failure, 0) + 1
    n = len(rows)
    return {
        "runs": n,
        "pass_rate": sum(r.passed for r in rows) / n,
        "reliable_tasks": sum(all(v) for v in by_task.values()),
        "tasks": len(by_task),
        "cost_per_task_usd": sum(r.cost_usd for r in rows) / n,
        "tool_calls_per_task": sum(r.tool_calls for r in rows) / n,
        "failures": failures,
    }


def mcnemar_p(broke: int, fixed: int) -> float:
    """Exact two-sided McNemar test on the discordant pairs."""
    n = broke + fixed
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(min(broke, fixed) + 1)) / 2**n
    return min(1.0, 2 * tail)


def compare(baseline: dict, candidate: dict, trials: int) -> dict:
    a, b = run_arm(baseline, trials), run_arm(candidate, trials)
    broke = [y for x, y in zip(a, b) if x.passed and not y.passed]
    fixed = sum(1 for x, y in zip(a, b) if y.passed and not x.passed)
    p = mcnemar_p(len(broke), fixed)
    sa, sb = summarise(a), summarise(b)
    delta = sb["pass_rate"] - sa["pass_rate"]
    if p < 0.05 and delta < 0:
        verdict = "Regression"
    elif p < 0.05 and delta > 0:
        verdict = "Improvement"
    else:
        verdict = "No clear change"
    tasks = []
    for task in TASKS:
        ra = [r for r in a if r.task == task.id]
        rb = [r for r in b if r.task == task.id]
        worst = next((r for r in rb if not r.passed), rb[0])
        tasks.append({
            "id": task.id,
            "question": task.question,
            "baseline_passed": sum(r.passed for r in ra),
            "candidate_passed": sum(r.passed for r in rb),
            "trials": trials,
            "failure": "" if worst.passed else worst.failure,
            "trial": worst.trial,
        })
    return {
        "baseline": sa, "candidate": sb, "delta": delta, "p_value": p, "verdict": verdict,
        "broke": len(broke), "fixed": fixed, "tasks": tasks,
        "changed": [k for k in FACTORS if baseline[k] != candidate[k]],
    }


def attribute(baseline: dict, candidate: dict, trials: int) -> dict:
    """Put each changed factor back on its own and measure how much of the drop returns."""
    base = summarise(run_arm(baseline, trials))["pass_rate"]
    cand = summarise(run_arm(candidate, trials))["pass_rate"]
    drop = base - cand
    rows = []
    for key in FACTORS:
        if baseline[key] == candidate[key]:
            continue
        arm = summarise(run_arm({**candidate, key: baseline[key]}, trials))
        rows.append({
            "factor": key,
            "label": FACTORS[key]["label"],
            "from": candidate[key],
            "to": baseline[key],
            "pass_rate": arm["pass_rate"],
            "recovered": (arm["pass_rate"] - cand) / drop if drop > 0 else 0.0,
            "cost_per_task_usd": arm["cost_per_task_usd"],
        })
    rows.sort(key=lambda r: (-r["recovered"], r["cost_per_task_usd"]))
    return {"baseline_pass_rate": base, "candidate_pass_rate": cand, "rows": rows}


def resolve(overrides: dict) -> dict:
    config = dict(BASELINE)
    for key, value in overrides.items():
        if key not in FACTORS or value not in FACTORS[key]["options"]:
            raise ValueError(f"unknown setting: {key}={value}")
        config[key] = value
    return config
