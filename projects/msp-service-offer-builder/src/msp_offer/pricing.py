"""Sizing and pricing: front-end data to back-end storage, cost, price and the partner's case versus doing it themselves."""
from __future__ import annotations

import math

from .catalog import (
    COMPLIANCE,
    DIY_COST_PER_TB,
    LABOUR_RATE,
    PER_WORKLOAD_FEE,
    SOVEREIGN_UPLIFT,
    TIERS,
)


def tier_by_name(name: str) -> dict:
    return next(t for t in TIERS if t["name"] == name)


def size(front_tb: float, change_pct: float, retention_d: float, dedupe: float) -> dict:
    """One full copy plus daily changed data for the retention window, reduced by the tier's data reduction ratio."""
    raw = front_tb + front_tb * (change_pct / 100) * retention_d
    return {"front_tb": front_tb, "raw_tb": round(raw, 1), "stored_tb": round(raw / dedupe, 1)}


def price(tier_name: str, front_tb: float, workloads: int, change_pct: float = 3.0,
          sovereign: bool = False, retention_d: float | None = None) -> dict:
    t = tier_by_name(tier_name)
    ret = retention_d or t["retention_d"]
    sz = size(front_tb, change_pct, ret, t["dedupe"])
    parts = {
        "storage": sz["stored_tb"] * t["tb_cost"],
        "operations": front_tb * t["ops_h_per_tb"] * LABOUR_RATE,
        "workload_fees": workloads * PER_WORKLOAD_FEE[tier_name],
    }
    cost = math.fsum(parts.values()) * (1 + SOVEREIGN_UPLIFT if sovereign else 1)
    monthly = cost / (1 - t["margin"])
    diy = front_tb * DIY_COST_PER_TB * (1 + 0.5 * (tier_name != "Bronze"))
    return {
        "tier": tier_name, "sizing": sz, "sovereign": sovereign,
        "cost_parts": {k: round(v, 2) for k, v in parts.items()},
        "monthly_cost": round(cost, 2), "monthly_price": round(monthly, 2),
        "price_per_tb": round(monthly / front_tb, 2), "margin_pct": round(t["margin"] * 100),
        "customer_diy_monthly": round(diy, 2),
        "customer_saving_pct": round((1 - monthly / diy) * 100, 1),
    }


def compliance_fit(tier_name: str, claims: dict, frameworks: list[str]) -> list[dict]:
    t = tier_by_name(tier_name)
    have = {
        "sovereign_region": claims["sovereign_region"],
        "retention_policy": claims["retention_d"] is not None,
        "immutable": t["immutable"] and claims["immutable"],
        "restore_test": claims["restore_test_days"] is not None and claims["restore_test_days"] <= 365,
    }
    out = []
    for fw in frameworks:
        spec = COMPLIANCE.get(fw)
        if not spec:
            continue
        missing = [n for n in spec["needs"] if not have[n]]
        out.append({"framework": fw, "supported": not missing, "missing": missing, "note": spec["note"]})
    return out
