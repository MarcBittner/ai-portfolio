"""Placement rule. Every decision is derived from measured numbers plus stated cost rates."""

from __future__ import annotations

import re

from .bench import TIER_NAMES, WORKLOADS

RATES = {"sor": 2.0, "serving": 3.5, "batch": 0.6}
HEAVY_P50_MS = 150.0  # a workload that takes this long on any tier is a scan, not a lookup
MAX_PENALTY = 1.5
SHARED = ("sor", "serving")


def cost_per_1m(p50_ms: float, tier: str) -> float:
    return round(p50_ms / 1000 * 1_000_000 * RATES[tier] / 3600, 2)


def place(report: dict, slo: dict[str, float] | None = None) -> list[dict]:
    rows = []
    for w in WORKLOADS:
        target = float((slo or {}).get(w.key, w.slo_ms))
        lat = report["latency"][w.key]
        heavy = max(lat[t]["p50"] for t in lat) > HEAVY_P50_MS
        options = []
        for tier, m in lat.items():
            why = []
            if m["p95"] > target:
                why.append(f"p95 {m['p95']} ms is over the {target:g} ms target")
            pen = report["isolation"][tier]["penalty"]
            if heavy and tier in SHARED and pen >= MAX_PENALTY:
                why.append(f"a heavy scan here slows light queries {pen}x")
            options.append({"tier": tier, "p50": m["p50"], "p95": m["p95"],
                            "cost_per_1m": cost_per_1m(m["p50"], tier),
                            "ok": not why, "why_not": "; ".join(why)})
        ok = [o for o in options if o["ok"]]
        if ok:
            best = min(ok, key=lambda o: (o["cost_per_1m"], o["p95"]))
            verdict = "meets target"
        else:
            best = min(options, key=lambda o: o["p95"])
            verdict = "no tier meets the target; fastest shown"
        rows.append({"key": w.key, "name": w.name, "shape": w.shape, "target_ms": target,
                     "heavy": heavy, "tier": best["tier"], "tier_name": TIER_NAMES[best["tier"]],
                     "verdict": verdict, "chosen": best, "options": options})
    return rows


def evidence_numbers(report: dict, rows: list[dict]) -> set[float]:
    nums: set[float] = set()
    for r in rows:
        nums.add(r["target_ms"])
        nums.update(float(n) for n in re.findall(r"\d+", r["name"]))
        for o in r["options"]:
            nums.update((o["p50"], o["p95"], o["cost_per_1m"]))
    for iso in report["isolation"].values():
        nums.update((iso["alone_p95"], iso["loaded_p95"], iso["penalty"]))
    return nums

