"""The no-model baseline: apply the safe rule that saves most until every namespace is inside budget."""

from __future__ import annotations

from functools import lru_cache

from . import rules as R
from .fleet import METRICS, SCENARIOS

# kept beyond what consumers require, so quantile estimates stay usable
_SPREAD = ("0.1", "0.5", "1", "5", "30", "+Inf")


def candidates(sc) -> list[dict]:
    out: list[dict] = []
    for metric, labels in METRICS.items():
        out.append({"op": "drop_metric", "metric": metric})
        out += [{"op": "drop_label", "metric": metric, "label": lb} for lb in labels]
        if "le" in labels:
            need = {b for c in sc.consumers if c.metric == metric for b in c.buckets}
            out.append({"op": "keep_buckets", "metric": metric, "buckets": [b for b in R.BUCKETS if b in need | set(_SPREAD)]})
    need_days = max(c.hot_days for c in sc.consumers)
    out.append({"op": "hot_days", "days": need_days})
    return [r for r in out if not R.check(sc, [r])]


@lru_cache(maxsize=8)
def plan(scenario_id: str) -> tuple[dict, ...]:
    sc = SCENARIOS[scenario_id]
    chosen: list[dict] = []
    pool = candidates(sc)
    if scenario_id == "cost-cut":
        chosen += [r for r in pool if r["op"] == "hot_days"]
    pool = [r for r in pool if r["op"] != "hot_days"]
    while pool:
        now = R.measure(sc, chosen)
        if now["within"] == len(now["namespaces"]) and scenario_id != "cost-cut":
            break

        def over(m: dict) -> int:
            return sum(max(0, n["series"] - n["budget"]) for n in m["namespaces"])

        def gain(r: dict, now=now) -> tuple[int, int]:
            m = R.measure(sc, chosen + [r])
            return over(now) - over(m), now["series"] - m["series"]

        best = max(pool, key=gain)
        if gain(best)[1] <= 0:
            break
        chosen.append(best)
        pool.remove(best)
    return tuple(chosen)
