"""Assembles the offer page from a runbook, a partner profile and the calculators."""
from __future__ import annotations

from . import pricing, runbook
from .catalog import TIERS


def build(text: str, profile: dict) -> dict:
    claims = runbook.parse(text)
    cls = runbook.classify(claims)
    tier = cls["tier"] or "Bronze"
    sellable = cls["tier"] is not None
    p = pricing.price(tier, profile["front_tb"], profile["workloads"], profile.get("change_pct", 3.0),
                      profile.get("sovereign", False))
    t = pricing.tier_by_name(tier)
    return {
        "claims": claims, "classification": cls, "sellable": sellable,
        "offer_tier": tier,
        "sla": {"rpo_h": t["rpo_h"], "rto_h": t["rto_h"], "retention_d": t["retention_d"],
                "restore_test_days": t["restore_test_days"], "immutable": t["immutable"],
                "isolated_recovery": t["isolated_recovery"]},
        "pricing": p,
        "compliance": pricing.compliance_fit(tier, claims, profile.get("frameworks", [])),
        "ladder": [pricing.price(x["name"], profile["front_tb"], profile["workloads"],
                                 profile.get("change_pct", 3.0), profile.get("sovereign", False))
                   | {"name": x["name"]} for x in TIERS],
        "profile": profile,
    }


def allowed_numbers(o: dict) -> set[float]:
    p, s = o["pricing"], o["sla"]
    vals = [p["monthly_price"], p["price_per_tb"], p["monthly_cost"], p["customer_saving_pct"], p["margin_pct"],
            p["sizing"]["stored_tb"], p["sizing"]["raw_tb"], p["sizing"]["front_tb"], s["rpo_h"], s["rto_h"],
            s["retention_d"], s["restore_test_days"], o["profile"]["workloads"], o["profile"]["front_tb"]]
    out = set()
    for v in vals:
        out |= {float(v), round(float(v))}
        out.add(round(float(v), 1))
    return out
