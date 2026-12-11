"""Months until each resource reaches its limit under a monthly traffic growth rate. Pure arithmetic."""

from __future__ import annotations

import math

from . import data as d

BUFFER_MONTHS = 1.5
WEEKS_PER_MONTH = 4.33


def months_to_limit(current: float, limit: float, growth_pct: float, elasticity: float) -> float | None:
    r = (1 + growth_pct / 100) ** elasticity - 1
    if r <= 0:
        return None
    return math.log(limit / current) / math.log(1 + r)


def rows(growth_pct: float) -> list[dict]:
    out = []
    for lim in d.LIMITS:
        m = months_to_limit(lim["current"], lim["limit"], growth_pct, lim["elasticity"])
        lead = lim["weeks"] / WEEKS_PER_MONTH
        slack = None if m is None else round(m - lead - BUFFER_MONTHS, 1)
        if m is None:
            status = "safe"
        elif slack < 0:
            status = "late"
        elif m <= 6 + lead:
            status = "in_horizon"
        else:
            status = "safe"
        out.append({**lim, "utilisation_pct": round(100 * lim["current"] / lim["limit"]), "months": None if m is None else round(m, 1),
                    "lead_months": round(lead, 1), "slack_months": slack, "status": status})
    out.sort(key=lambda r: (r["months"] is None, r["months"] or 0))
    return out


def required(growth_pct: float) -> list[dict]:
    return [r for r in rows(growth_pct) if r["status"] in ("late", "in_horizon")]
