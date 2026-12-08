"""Goals, candidate table and the code-side check of the model's pick."""

from __future__ import annotations

from functools import lru_cache

from . import sim

GOALS = {
    "cheap-by-deadline": {"label": "Cheapest, done within 50 minutes, nothing lost", "max_s": 3000, "max_cost": None, "objective": "cost"},
    "fast-by-budget": {"label": "Fastest, spending at most $12, nothing lost", "max_s": None, "max_cost": 12.0, "objective": "time"},
    "no-failures-any-cost": {"label": "Zero failed rollouts and the least GPU time wasted", "max_s": None, "max_cost": None, "objective": "lost"},
}
LETTERS = "ABCDEF"


@lru_cache(maxsize=64)
def run(policy_id: str, workload: str, pressure: str) -> dict:
    return sim.simulate(sim.BY_ID[policy_id], workload, pressure)


def summary(r: dict) -> dict:
    return {k: v for k, v in r.items() if k != "timeline"}


def compare(workload: str, pressure: str) -> list[dict]:
    return [{"letter": LETTERS[i], **summary(run(p.id, workload, pressure))} for i, p in enumerate(sim.POLICIES)]


def feasible(row: dict, goal: dict) -> bool:
    if row["failed"]:
        return False
    if goal["max_s"] is not None and row["makespan_s"] > goal["max_s"]:
        return False
    return not (goal["max_cost"] is not None and row["cost_usd"] > goal["max_cost"])


def _key(row: dict, goal: dict) -> tuple:
    return {"cost": (row["cost_usd"], row["makespan_s"]), "time": (row["makespan_s"], row["cost_usd"]), "lost": (row["lost_gpu_s"], row["cost_usd"])}[goal["objective"]]


def best(rows: list[dict], goal: dict) -> dict | None:
    ok = [r for r in rows if feasible(r, goal)]
    return min(ok, key=lambda r: _key(r, goal)) if ok else None


def option_text(row: dict) -> str:
    return f"{row['letter']}: {row['label']} - {round(row['makespan_s'] / 60)} min, ${row['cost_usd']:.2f}, {row['failed']} failed, {row['lost_gpu_s']} GPU-s lost"


def judge(rows: list[dict], goal: dict, letter: str | None) -> dict:
    """Code decides: the model's pick is accepted only when it is feasible, and is compared with the true optimum."""
    opt = best(rows, goal)
    chosen = next((r for r in rows if r["letter"] == letter), None)
    if chosen is None:
        verdict = "unparseable"
    elif not feasible(chosen, goal):
        verdict = "infeasible"
    elif opt and chosen["letter"] == opt["letter"]:
        verdict = "optimal"
    else:
        verdict = "feasible-not-optimal"
    return {"verdict": verdict, "optimum": opt["letter"] if opt else None, "accepted": verdict in ("optimal", "feasible-not-optimal")}
