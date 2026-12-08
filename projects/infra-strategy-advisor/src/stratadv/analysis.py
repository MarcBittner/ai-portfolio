"""Deterministic fleet analyses: error budgets, cost levers, upgrade waves, identity findings."""

from __future__ import annotations

import math

from . import fleet as fl


def _ver(v: str) -> tuple[int, int]:
    a, b = v.split(".")
    return int(a), int(b)


def budgets() -> list[dict]:
    rows = []
    for tid, t in fl.TENANTS.items():
        if t["slo"] is None:
            rows.append({"tenant": tid, "cluster": t["cluster"], "tier": t["tier"], "slo": None, "status": "no_slo", "remaining_pct": None})
            continue
        budget = (100 - t["slo"]) / 100 * fl.WINDOW_MIN
        spent = (100 - t["avail"]) / 100 * fl.WINDOW_MIN
        left = round(100 * (1 - spent / budget), 1)
        status = "frozen" if left <= 0 else "watch" if left < 25 else "ok"
        rows.append({"tenant": tid, "cluster": t["cluster"], "tier": t["tier"], "slo": t["slo"], "budget_min": round(budget, 1),
                     "spent_min": round(spent, 1), "remaining_pct": left, "status": status})
    return rows


def cost() -> dict:
    per, rs_total, spot_total = [], [], []
    after_od = []
    for tid, t in fl.TENANTS.items():
        needed = t["p95"] / fl.TARGET_UTIL
        excess = max(0.0, t["req"] - needed)
        rs = t["usd"] * excess / t["req"] * fl.REALISATION
        remaining = t["usd"] - rs
        od = remaining * t["od"]
        spot = od * fl.SPOT_SHIFT * fl.SPOT_DISCOUNT if (t["spot_ok"] and t["tier"] > 1) else 0.0
        rs_total.append(rs)
        spot_total.append(spot)
        after_od.append(od - spot / fl.SPOT_DISCOUNT if spot else od)
        per.append({"tenant": tid, "cluster": t["cluster"], "usd": t["usd"], "cpu_requested": t["req"], "cpu_p95": t["p95"],
                    "utilisation_pct": round(100 * t["p95"] / t["req"]), "rightsize_usd": round(rs), "spot_usd": round(spot)})
    steady_od = math.fsum(after_od)
    commit_add = max(0.0, fl.COMMIT_TARGET * steady_od - fl.CURRENT_COMMIT_USD)
    return {"tenants": per, "rightsize_usd": round(math.fsum(rs_total)), "spot_usd": round(math.fsum(spot_total)),
            "commit_usd": round(commit_add * fl.COMMIT_DISCOUNT), "commit_add_usd": round(commit_add),
            "steady_on_demand_usd": round(steady_od), "current_commit_usd": fl.CURRENT_COMMIT_USD,
            "total_usd": round(math.fsum(t["usd"] for t in fl.TENANTS.values()))}


def upgrades() -> dict:
    bud = {b["tenant"]: b for b in budgets()}
    rows = []
    for name, c in fl.CLUSTERS.items():
        skew = (fl.LATEST[1] - _ver(c["version"])[1])
        tenants = [t for t, v in fl.TENANTS.items() if v["cluster"] == name]
        frozen = [t for t in tenants if bud[t]["status"] == "frozen"]
        rows.append({"cluster": name, "env": c["env"], "region": c["region"], "version": c["version"], "skew": skew,
                     "support_days_left": c["support_days_left"], "urgent": c["support_days_left"] < 60 and skew > 0,
                     "tier1": sum(fl.TENANTS[t]["tier"] == 1 for t in tenants), "frozen": frozen})
    todo = [r for r in rows if r["skew"] > 0]
    order = {"stage": 0, "dr": 1, "prod": 2}
    todo.sort(key=lambda r: (bool(r["frozen"]), order[r["env"]], r["tier1"], r["support_days_left"]))
    waves = []
    for i, r in enumerate(todo, 1):
        gate = "hold" if r["frozen"] else "go"
        why = ("error budget exhausted for " + ", ".join(r["frozen"]) + ": change freeze until it recovers") if r["frozen"] else \
            f"{r['env']} cluster, {r['tier1']} tier-1 tenant(s), {r['skew']} minor version(s) behind"
        waves.append({"wave": i, "cluster": r["cluster"], "from": r["version"], "steps": r["skew"], "gate": gate, "reason": why})
    return {"latest": f"{fl.LATEST[0]}.{fl.LATEST[1]}", "clusters": rows, "waves": waves,
            "urgent": [r["cluster"] for r in rows if r["urgent"]]}


def identity() -> list[dict]:
    shared: dict[str, list[str]] = {}
    for tid, t in fl.TENANTS.items():
        if t["identity"] == "shared_role":
            shared.setdefault(t["cluster"], []).append(tid)
    out = []
    for tid, t in fl.TENANTS.items():
        if t["identity"] == "static_key":
            sev = "high" if t["key_age"] > 90 else "medium"
            out.append({"id": f"ID-{tid}-key", "tenant": tid, "severity": sev, "points": 8 if sev == "high" else 4,
                        "finding": f"static access key {t['key_age']} days old instead of workload identity"})
        if t["identity"] == "shared_role":
            peers = [p for p in shared[t["cluster"]] if p != tid]
            out.append({"id": f"ID-{tid}-shared", "tenant": tid, "severity": "high", "points": 8,
                        "finding": f"IAM role shared with {', '.join(peers)}: no tenant isolation"})
        if t["wildcard"]:
            out.append({"id": f"ID-{tid}-wild", "tenant": tid, "severity": "high", "points": 8, "finding": "wildcard action in the role policy"})
    return out
