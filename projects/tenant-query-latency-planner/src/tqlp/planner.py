"""Plan search: pick the cheapest layout that meets every tenant's p99 target.

Ladder, cheapest first: keep the shared pool, give each tenant a quota, scale the shared pool,
quotas plus scaling, then quotas plus a rate cap on tenants running far above their baseline
(that one rejects traffic, so it comes last). When nothing fits the budget the planner protects
tenants in tier order and says which ones will miss.
"""

from __future__ import annotations

import math

from .model import RANK, TIERS, isolated_p99, min_workers, shared_p99

BURST_CAP = 1.5


def _eval(tenants: list[dict], layout: dict) -> dict[str, float]:
    if layout["mode"] == "shared":
        return shared_p99(tenants, layout["workers"])
    return isolated_p99(tenants, layout["alloc"])


def _row(t: dict, p99: float, throttled: float | None) -> dict:
    target = TIERS[t["tier"]]
    return {"name": t["name"], "tier": t["tier"], "qps": t["qps"], "admitted_qps": throttled if throttled is not None else t["qps"],
            "p99_ms": None if math.isinf(p99) else round(p99), "unstable": math.isinf(p99), "slo_ms": target, "ok": p99 <= target}


def _quota_alloc(tenants: list[dict], budget: int) -> dict[str, int] | None:
    need = {}
    for t in tenants:
        c = min_workers(t)
        if c is None:
            return None
        need[t["name"]] = c
    return need if sum(need.values()) <= budget else None


def _throttled(tenants: list[dict]) -> tuple[list[dict], dict[str, float]]:
    out, cuts = [], {}
    for t in tenants:
        cap = t["baseline_qps"] * BURST_CAP
        if t["qps"] > cap:
            cuts[t["name"]] = round(cap, 2)
            out.append({**t, "qps": cap})
        else:
            out.append(t)
    return out, cuts


def _degrade(tenants: list[dict], budget: int) -> tuple[dict[str, int], dict[str, float]]:
    """Fill the budget in tier order; whoever is left gets what remains and will miss."""
    alloc, left = {}, budget
    for t in sorted(tenants, key=lambda x: (RANK[x["tier"]], x["name"])):
        need = min_workers(t) or math.ceil(t["qps"] * t["svc"]) + 1
        give = min(need, left)
        alloc[t["name"]] = give
        left -= give
    return alloc, {}


def plan(tenants: list[dict], current_workers: int, budget: int) -> dict:
    before = shared_p99(tenants, current_workers)
    names = [t["name"] for t in tenants]
    options: list[dict] = []

    def consider(label: str, layout: dict, view: list[dict], cuts: dict[str, float]) -> dict:
        res = _eval(view, layout)
        total = layout["workers"] if layout["mode"] == "shared" else sum(layout["alloc"].values())
        rows = [_row(t, res[t["name"]], cuts.get(t["name"])) for t in tenants]
        o = {"strategy": label, "layout": layout, "workers": total, "cuts": cuts, "rows": rows, "meets_all": all(r["ok"] for r in rows)}
        options.append(o)
        return o

    chosen = consider("keep the shared pool", {"mode": "shared", "workers": current_workers}, tenants, {})
    if not chosen["meets_all"]:
        chosen = None
        quota = _quota_alloc(tenants, current_workers)
        if quota:
            chosen = consider("per-tenant quotas", {"mode": "isolated", "alloc": quota}, tenants, {})
        else:
            options.append({"strategy": "per-tenant quotas", "workers": None, "meets_all": False, "why_not": f"the tenants need more than the {current_workers} workers you have"})
        if chosen is None:
            for n in range(current_workers + 1, budget + 1):
                if all(v <= TIERS[t["tier"]] for t, v in zip(tenants, (shared_p99(tenants, n)[x] for x in names), strict=True)):
                    chosen = consider(f"scale the shared pool to {n}", {"mode": "shared", "workers": n}, tenants, {})
                    break
            else:
                options.append({"strategy": "scale the shared pool", "workers": None, "meets_all": False, "why_not": f"even {budget} workers leave a tenant over target"})
        if chosen is None:
            quota = _quota_alloc(tenants, budget)
            if quota:
                chosen = consider("per-tenant quotas, scaled", {"mode": "isolated", "alloc": quota}, tenants, {})
            else:
                options.append({"strategy": "per-tenant quotas, scaled", "workers": None, "meets_all": False, "why_not": f"the tenants together need more than the budget of {budget}"})
        if chosen is None:
            view, cuts = _throttled(tenants)
            if cuts:
                quota = _quota_alloc(view, budget)
                if quota:
                    chosen = consider("per-tenant quotas, burst cap on " + ", ".join(cuts), {"mode": "isolated", "alloc": quota}, view, cuts)
                else:
                    options.append({"strategy": "quotas with a burst cap", "workers": None, "meets_all": False, "why_not": "still over budget after capping bursts"})
        if chosen is None:
            view, cuts = _throttled(tenants)
            alloc, _ = _degrade(view, budget)
            chosen = consider("degraded: protect higher tiers first", {"mode": "isolated", "alloc": alloc}, view, cuts)
    chosen["degraded"] = not chosen["meets_all"]
    chosen["before"] = [_row(t, before[t["name"]], None) for t in tenants]
    chosen["current_workers"], chosen["budget"] = current_workers, budget
    chosen["rejected"] = [{"strategy": o["strategy"], "why_not": o.get("why_not") or "left a tenant over its target"} for o in options if o is not chosen]
    chosen["misses"] = [r["name"] for r in chosen["rows"] if not r["ok"]]
    return chosen
