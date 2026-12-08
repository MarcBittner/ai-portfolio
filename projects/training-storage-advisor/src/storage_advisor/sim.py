"""Deterministic model: placement, throughput, cost, forecast, checkpoint retention."""

from __future__ import annotations

import copy
import math
from typing import Any

Env = dict[str, Any]


def retained_indices(n: int, policy: dict[str, Any] | None) -> list[int]:
    if policy is None:
        return list(range(1, n + 1))
    keep: set[int] = set(range(max(1, n - int(policy.get("keep_last", 0)) + 1), n + 1))
    k = int(policy.get("keep_every") or 0)
    if k > 0:
        keep.update(range(k, n + 1, k))
    if policy.get("keep_final", True) and n:
        keep.add(n)
    return sorted(keep)


def ckpt_count(c: dict[str, Any]) -> int:
    return int(c["run_hours"] * 60 // c["interval_min"])


def ckpt_retained_tb(c: dict[str, Any]) -> float:
    return len(retained_indices(ckpt_count(c), c["policy"])) * c["size_tb"]


def worst_milestone_gap_h(c: dict[str, Any], policy: dict[str, Any] | None) -> float:
    idx = retained_indices(ckpt_count(c), policy)
    if not idx:
        return float("inf")
    pts = [0, *idx]
    return max(b - a for a, b in zip(pts, pts[1:], strict=False)) * c["interval_min"] / 60


def used_tb(env: Env, tier: str) -> float:
    total = sum(d["placement"].get(tier, 0.0) for d in env["datasets"])
    total += sum(ckpt_retained_tb(c) for c in env["checkpoints"] if c["tier"] == tier)
    return round(total, 4)


def slope(values: list[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    mx, my = (n - 1) / 2, sum(values) / n
    num = sum((i - mx) * (v - my) for i, v in enumerate(values))
    den = sum((i - mx) ** 2 for i in range(n))
    return round(num / den, 4)


def forecast(env: Env, tier: str) -> dict[str, Any] | None:
    hist = env["history"].get(tier)
    if not hist:
        return None
    daily = slope(hist)
    cap = env["tiers"][tier]["capacity_tb"]
    used = used_tb(env, tier)
    limit = 0.95 * cap
    days = None if daily <= 0 else round(max(0.0, (limit - used) / daily), 1)
    return {"tier": tier, "daily_tb": daily, "used_tb": used, "limit_tb": round(limit, 2),
            "days_to_95": days}


def dataset_demand(env: Env, ds_id: str) -> float:
    return sum(j["demand_gbps"] for j in env["jobs"] if j["dataset"] == ds_id)


def throughput(env: Env) -> dict[str, Any]:
    """Per dataset: demand is split across tiers by placement; each part is capped by the
    tier's metadata rate x file size, then tier bandwidth is shared proportionally."""
    parts: list[tuple[str, str, float, float, bool]] = []
    for d in env["datasets"]:
        total = sum(d["placement"].values())
        demand = dataset_demand(env, d["id"])
        for tier, tb in d["placement"].items():
            if tb <= 0 or total <= 0:
                continue
            want = demand * tb / total
            cap = env["tiers"][tier]["meta_ops"] * d["avg_file_kb"] / 1e6
            parts.append((d["id"], tier, min(want, cap), want, want > cap))
    load: dict[str, float] = {}
    for _, tier, deliver, _, _ in parts:
        load[tier] = load.get(tier, 0.0) + deliver
    factor = {t: min(1.0, env["tiers"][t]["read_gbps"] / v) for t, v in load.items() if v > 0}
    ds: dict[str, dict[str, Any]] = {}
    for did, tier, deliver, want, capped in parts:
        e = ds.setdefault(did, {"demand": 0.0, "delivered": 0.0, "limit": None, "limit_tier": None})
        e["demand"] += want
        e["delivered"] += deliver * factor.get(tier, 1.0)
        if capped:
            e["limit"], e["limit_tier"] = "metadata", tier
        elif factor.get(tier, 1.0) < 1 and e["limit"] is None:
            e["limit"], e["limit_tier"] = "bandwidth", tier
    for e in ds.values():
        e["stall"] = round(1 - e["delivered"] / e["demand"], 4) if e["demand"] else 0.0
        e["demand"] = round(e["demand"], 3)
        e["delivered"] = round(e["delivered"], 3)
    idle = 0.0
    jobs = {}
    for j in env["jobs"]:
        stall = ds.get(j["dataset"], {}).get("stall", 0.0)
        cost = j["gpus"] * 24 * env["gpu_hour_usd"] * stall
        jobs[j["id"]] = {"stall": stall, "idle_usd_day": round(cost, 2)}
        idle += cost
    return {"datasets": ds, "jobs": jobs, "tier_load": {t: round(v, 3) for t, v in load.items()},
            "idle_usd_day": round(idle, 2)}


def storage_usd_month(env: Env) -> float:
    return round(sum(used_tb(env, t) * v["usd_tb_month"] for t, v in env["tiers"].items()), 2)


def summary(env: Env) -> dict[str, Any]:
    thr = throughput(env)
    tiers = {}
    for name, t in env["tiers"].items():
        u = used_tb(env, name)
        tiers[name] = {**t, "used_tb": u, "util_pct": round(100 * u / t["capacity_tb"], 1),
                       "load_gbps": thr["tier_load"].get(name, 0.0),
                       "usd_month": round(u * t["usd_tb_month"], 2)}
    return {
        "tiers": tiers,
        "datasets": [{**d, "total_tb": round(sum(d["placement"].values()), 3),
                      **thr["datasets"].get(d["id"], {})} for d in env["datasets"]],
        "jobs": [{**j, **thr["jobs"][j["id"]]} for j in env["jobs"]],
        "checkpoints": [{**c, "count": ckpt_count(c),
                         "retained": len(retained_indices(ckpt_count(c), c["policy"])),
                         "retained_tb": round(ckpt_retained_tb(c), 3)} for c in env["checkpoints"]],
        "forecasts": [f for t in env["tiers"] if (f := forecast(env, t))],
        "idle_usd_day": thr["idle_usd_day"],
        "storage_usd_month": storage_usd_month(env),
    }


def ckpt_overhead(env: Env, c: dict[str, Any]) -> dict[str, float]:
    secs = c["size_tb"] * 1000 / env["tiers"][c["tier"]]["write_gbps"]
    return {"write_s": round(secs, 1), "pct_time": round(100 * secs / (c["interval_min"] * 60), 2)}


def optimal_policy(c: dict[str, Any], max_gap_h: float = 6.0) -> dict[str, Any]:
    return {"keep_last": 3, "keep_every": max(1, int(max_gap_h * 60 // c["interval_min"])),
            "keep_final": True}


def simulate_policy(env: Env, c: dict[str, Any], policy: dict[str, Any] | None) -> dict[str, Any]:
    n = ckpt_count(c)
    idx = retained_indices(n, policy)
    tb = round(len(idx) * c["size_tb"], 3)
    price = env["tiers"][c["tier"]]["usd_tb_month"]
    return {"produced": n, "retained": len(idx), "retained_tb": tb,
            "usd_month": round(tb * price, 2),
            "worst_milestone_gap_h": round(worst_milestone_gap_h(c, policy), 1),
            "rollback_min": c["interval_min"], "overhead": ckpt_overhead(env, c)}


def parse(change: str) -> tuple[str, list[str]]:
    kind, *args = change.split(":")
    return kind, args


def apply_change(env: Env, change: str) -> Env:
    out = copy.deepcopy(env)
    kind, a = parse(change)
    ds = {d["id"]: d for d in out["datasets"]}
    if kind == "promote":
        d, tb, to = ds[a[0]], float(a[1]), a[2]
        left = tb
        for tier in [t for t in d["placement"] if t != to]:
            take = min(left, d["placement"][tier])
            d["placement"][tier] = round(d["placement"][tier] - take, 4)
            left = round(left - take, 4)
            if d["placement"][tier] <= 0:
                del d["placement"][tier]
        d["placement"][to] = round(d["placement"].get(to, 0.0) + tb - left, 4)
    elif kind == "demote":
        d = ds[a[0]]
        d["placement"] = {"cold": sum(d["placement"].values())}
    elif kind == "repack":
        ds[a[0]]["avg_file_kb"] = 1_048_576
    elif kind == "retention":
        cp = next(c for c in out["checkpoints"] if c["id"] == a[0])
        cp["policy"] = {"keep_last": int(a[1]), "keep_every": int(a[2]), "keep_final": True}
    elif kind == "expand":
        out["tiers"][a[0]]["capacity_tb"] += float(a[1])
    else:
        raise ValueError(f"unknown change {change}")
    return out


def replay(env: Env, applied: list[str]) -> Env:
    for c in applied:
        env = apply_change(env, c)
    return env


def waves(tb: float, max_tb: float) -> int:
    return max(1, math.ceil(tb / max_tb))
