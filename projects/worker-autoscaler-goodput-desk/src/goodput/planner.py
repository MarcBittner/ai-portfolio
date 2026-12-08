"""Rule baseline: coordinate search over the policy space, scored by the simulator, limited to gate-passing policies."""

from __future__ import annotations

from dataclasses import asdict, replace
from functools import lru_cache

from .guard import check
from .scenarios import SCENARIOS, Policy, Scenario
from .sim import simulate


def score(result: dict) -> tuple:
    misses = [t for t in result["tenants"] if not t["met"]]
    # once an SLO is lost anyway, never buy a lower bill by leaving more work queued
    stranded = sum(t["backlog_at_end"] for t in result["tenants"]) if misses else 0
    return (len(misses), round(sum(min(t["p95_wait"] / t["slo"], 20) for t in misses)), stranded, result["cost"] + result["wasted_task_seconds"] / 100000)


def _options(sc: Scenario, p: Policy) -> dict[str, list]:
    q = sc.quota
    out = {
        "max_workers": sorted({p.max_workers, int(q * 0.6), int(q * 0.8), q}),
        "checkpoint": [False, True],
        "spot_share": [0.0, 0.25, 0.5, 0.75],
        "min_workers": sorted({p.min_workers, q // 10, q // 5, q // 3, q // 2}),
        "warm_pool": [0, 4, 10, 20],
        "backlog_per_worker": [1, 2, 4, 8],
        "tenant_cap": [0.5, 0.7, 1.0],
    }
    if sc.kind == "gpu":
        out["sharing"] = ["none", "partition", "timeslice"]
    if all(t.trusted for t in sc.tenants):
        out["isolation"] = ["container", "sandbox", "microvm"]
    return out


@lru_cache(maxsize=16)
def plan(scenario_id: str) -> tuple[Policy, dict]:
    sc = SCENARIOS[scenario_id]
    best = sc.current
    if check(sc, best):
        best = replace(best, checkpoint=True)
    best_res = simulate(sc, best)
    best_key = (bool(check(sc, best)), score(best_res))
    for _ in range(2):
        for name, values in _options(sc, best).items():
            for value in values:
                cand = replace(best, **{name: value})
                if cand == best or check(sc, cand):
                    continue
                res = simulate(sc, cand)
                if (False, score(res)) < best_key:
                    best, best_res, best_key = cand, res, (False, score(res))
    return best, best_res


def diff(old: Policy, new: Policy) -> dict:
    a, b = asdict(old), asdict(new)
    return {k: {"from": a[k], "to": b[k]} for k in a if a[k] != b[k]}
