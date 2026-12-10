"""Try every combination of changes in simulation and recommend the smallest one that
meets the target. Simple beats clever: a change that is not needed is not proposed."""

from __future__ import annotations

from functools import lru_cache
from itertools import combinations

from . import sim


@lru_cache(maxsize=128)
def options(scenario_id: str, seed: int = 1) -> tuple[dict, ...]:
    out = []
    keys = list(sim.CHANGES)
    for n in range(len(keys) + 1):
        for combo in combinations(keys, n):
            s = sim.summary(sim.run.__wrapped__(scenario_id, frozenset(combo), seed), seed)
            out.append({"changes": list(combo), **s})
    return tuple(out)


def recommend(scenario_id: str, seed: int = 1) -> dict:
    opts = options(scenario_id, seed)
    ok = [o for o in opts if o["meets_slo"]]
    if ok:
        best = min(ok, key=lambda o: (len(o["changes"]), o["backup_texts"], -o["on_time_pct"]))
    else:
        best = max(opts, key=lambda o: (o["on_time_pct"], -len(o["changes"])))
    singles = [o for o in opts if len(o["changes"]) == 1]
    return {"plan": best, "met": bool(ok), "singles": singles, "tried": len(opts)}


def judge(scenario_id: str, changes: list[str], seed: int = 1) -> dict:
    """Score a proposed plan (from a person or a model) against the same simulation."""
    plan = frozenset(c for c in changes if c in sim.CHANGES)
    got = sim.summary(sim.run(scenario_id, plan, seed), seed)
    best = recommend(scenario_id, seed)
    extra = sorted(plan - set(best["plan"]["changes"]))
    if not got["meets_slo"]:
        verdict, why = "rejected", (
            f"only {got['on_time_pct']}% of families are reached in 5 minutes; "
            "the target is 99%")
    elif len(plan) > len(best["plan"]["changes"]):
        verdict, why = "works, but more than needed", (
            "meets the target, but a smaller plan does too")
    else:
        verdict, why = "accepted", f"{got['on_time_pct']}% of families reached in 5 minutes"
    return {"changes": sorted(plan), "verdict": verdict, "why": why, "extra": extra,
            "result": got}
