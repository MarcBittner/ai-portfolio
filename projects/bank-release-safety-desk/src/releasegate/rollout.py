"""Rollout plan from the change and the error budget, and a deterministic canary simulation."""

from __future__ import annotations

import math

from . import rules

RINGS = {"low": (10, 100), "medium": (1, 10, 50, 100), "high": (1, 5, 25, 50, 100)}
BAKE_MIN = {"low": 10, "medium": 15, "high": 30}
BASELINE_ERR_PCT = 0.03
TRIGGER_MULT = 10
DETECT_MIN = 2
MANUAL_DETECT_MIN = 8
CONTRACT_BUDGET_MIN = round(rules.WINDOW_MIN * 0.1 / 100, 2)


def risk(spec: dict, findings: list[dict]) -> dict:
    base = 20 * spec["migration"] + 10 * spec["iam_wide"] + 5 * (spec["cost_delta"] > 0) + 3
    score = base + sum(rules.WEIGHT[f["severity"]] for f in findings)
    return {"score": score, "level": "low" if score < 15 else "medium" if score < 40 else "high"}


def rollback_minutes(spec: dict) -> int:
    if spec["rollback"] is None:
        return 15
    if spec["migration"]:
        return 6 if spec["expand_contract"] and spec["rollback"] == "tested" else 45
    return 3


def defect(spec: dict) -> dict | None:
    if spec["destructive"]:
        return {"from_share": 25, "error_pct": 3.1, "cause": "the migration locks the accounts table once a quarter of traffic writes to it"}
    if spec["migration"] and spec["rows"] and (spec["test_rows"] or 0) * 100 < spec["rows"]:
        return {"from_share": 50, "error_pct": 1.4, "cause": "a query plan that was only fast on a small staging table"}
    return None


def plan(spec: dict, findings: list[dict], ctx: dict) -> dict:
    r = risk(spec, findings)
    low_budget = any(f["rule_id"] == "CH-008" for f in findings)
    bake = BAKE_MIN[r["level"]] * (2 if low_budget else 1)
    rings = [{"name": ("pilot bank" if i == 0 and share < 100 else f"{share}% of banks" if share < 100 else "all banks"), "share": share, "bake_min": bake}
             for i, share in enumerate(RINGS[r["level"]])]
    return {"risk": r, "rings": rings,
            "triggers": {"error_pct": round((100 - rules.SLO_PCT) * TRIGGER_MULT, 2), "latency": "p95 above 2x baseline", "detect_min": DETECT_MIN},
            "rollback_min": rollback_minutes(spec), "human_checkpoint": low_budget or r["level"] == "high",
            "budget": {"slo_pct": rules.SLO_PCT, "total_min": rules.BUDGET_MIN, "used_min": ctx["budget_used"], "remaining_min": rules.remaining_budget(ctx)}}


def simulate(spec: dict, pl: dict, ctx: dict) -> dict:
    d = defect(spec)
    trigger = pl["triggers"]["error_pct"]
    steps, tripped = [], None
    for ring in pl["rings"]:
        bad = d is not None and ring["share"] >= d["from_share"]
        err = d["error_pct"] if bad else BASELINE_ERR_PCT
        steps.append({"ring": ring["name"], "share": ring["share"], "error_pct": err, "trigger_pct": trigger, "passed": err <= trigger})
        if err > trigger:
            tripped = ring
            break
    rb = pl["rollback_min"]
    gated = math.fsum([(DETECT_MIN + rb) * tripped["share"] / 100]) if tripped else 0.0
    big = (MANUAL_DETECT_MIN + rb) * 1.0 if d else 0.0
    used = ctx["budget_used"]
    return {"steps": steps, "defect": d, "tripped": tripped["name"] if tripped else None, "rolled_back": tripped is not None,
            "gated_burn_min": round(gated, 2), "big_bang_burn_min": round(big, 2),
            "gated_remaining_min": round(rules.BUDGET_MIN - used - gated, 2), "big_bang_remaining_min": round(rules.BUDGET_MIN - used - big, 2),
            "big_bang_breaches_contract": used + big > CONTRACT_BUDGET_MIN, "contract_budget_min": CONTRACT_BUDGET_MIN, "rollback_min": rb}
