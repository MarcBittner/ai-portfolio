"""Per-tenant cost view over synthetic month-to-date usage, with peer-relative anomaly flags."""

from __future__ import annotations

import random
import statistics

from .telemetry import TENANTS

TIER_BASE = {"enterprise": 4200.0, "standard": 1500.0, "starter": 420.0}
SPLIT = {"compute": 0.46, "analytics_storage": 0.24, "llm_tokens": 0.2, "egress": 0.1}
ANOMALY = {"delta": ("compute", 2.6, "stuck provisioning retries kept 14 pods alive"),
           "kestrel": ("llm_tokens", 3.4, "agent loop re-sent full context on every turn")}


def tenants() -> list[dict]:
    rng = random.Random(7)
    rows = []
    for name, tier in TENANTS:
        base = TIER_BASE[tier] * rng.uniform(0.85, 1.15)
        cats = {k: round(base * v * rng.uniform(0.9, 1.1), 2) for k, v in SPLIT.items()}
        note = ""
        if name in ANOMALY:
            cat, mult, note = ANOMALY[name]
            cats[cat] = round(cats[cat] * mult, 2)
        rows.append({"tenant": name, "tier": tier, "by_category": cats,
                     "mtd": round(sum(cats.values()), 2), "cause": note})
    for tier in TIER_BASE:
        peers = [r for r in rows if r["tier"] == tier]
        med = statistics.median(r["mtd"] for r in peers)
        for r in peers:
            r["vs_peer_median"] = round(r["mtd"] / med, 2)
            r["flag"] = r["vs_peer_median"] >= 1.6
            r["forecast_month"] = round(r["mtd"] * 30 / 18, 2)
    return rows


def summary() -> dict:
    rows = tenants()
    return {"day_of_month": 18, "total_mtd": round(sum(r["mtd"] for r in rows), 2),
            "tenants": rows, "flagged": [r["tenant"] for r in rows if r["flag"]],
            "note": "Synthetic figures. A tenant is flagged at 1.6x its tier's median."}
