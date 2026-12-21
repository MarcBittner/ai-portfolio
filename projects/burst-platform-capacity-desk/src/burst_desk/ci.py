"""CI critical path and test sharding for a pipeline expressed as stages with dependencies."""
from __future__ import annotations


STAGES = {
    "checkout": {"min": 0.3, "needs": []},
    "deps": {"min": 4.5, "needs": ["checkout"], "cacheable": True},
    "lint": {"min": 2.0, "needs": ["deps"]},
    "typecheck": {"min": 3.5, "needs": ["deps"]},
    "unit": {"min": 14.0, "needs": ["deps"], "shardable": True},
    "image": {"min": 6.0, "needs": ["deps"], "cacheable": True},
    "integration": {"min": 9.0, "needs": ["image", "unit"], "shardable": True},
    "deploy-staging": {"min": 3.0, "needs": ["integration", "lint", "typecheck"]},
}
CACHE_HIT = 0.15
SHARD_OVERHEAD = 0.4


def critical_path(durations: dict[str, float]) -> tuple[float, list[str]]:
    finish: dict[str, float] = {}
    prev: dict[str, str | None] = {}

    def f(n: str) -> float:
        if n not in finish:
            deps = STAGES[n]["needs"]
            best = max(deps, key=f, default=None)
            prev[n] = best
            finish[n] = (f(best) if best else 0.0) + durations[n]
        return finish[n]

    end = max(STAGES, key=f)
    path = [end]
    while prev[path[-1]]:
        path.append(prev[path[-1]])
    return round(finish[end], 1), path[::-1]


def shards_needed(minutes: float, target: float) -> int:
    n = 1
    while minutes / n + SHARD_OVERHEAD > target and n < 64:
        n += 1
    return n


def optimise(shard_target: float = 3.0, cache: bool = True) -> dict:
    base = {k: v["min"] for k, v in STAGES.items()}
    total, path = critical_path(base)
    new = dict(base)
    steps = []
    shards = {}
    for k, v in STAGES.items():
        if cache and v.get("cacheable"):
            new[k] = round(v["min"] * CACHE_HIT + 0.3, 1)
            steps.append(f"cache {k}: {v['min']} min -> {new[k]} min on a warm layer or dependency cache")
        if v.get("shardable"):
            n = shards_needed(v["min"], shard_target)
            shards[k] = n
            new[k] = round(v["min"] / n + SHARD_OVERHEAD, 1)
            steps.append(f"shard {k} into {n}: {v['min']} min -> {new[k]} min per shard (target {shard_target})")
    after, path_after = critical_path(new)
    return {"before_min": total, "before_path": path, "after_min": after, "after_path": path_after,
            "shards": shards, "steps": steps, "budget_min": 10, "within_budget": after <= 10,
            "speedup": round(total / after, 1), "total_runner_min_after": round(
                sum(new[k] * shards.get(k, 1) for k in new), 1),
            "stage_minutes_before": base, "stage_minutes_after": new}


