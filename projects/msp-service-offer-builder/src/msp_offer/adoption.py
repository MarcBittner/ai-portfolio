"""Workshop-to-launch tracker over a synthetic programme log."""
from __future__ import annotations

import math

LOG = [
    {"partner": "Partner A", "region": "EMEA", "workshop_day": 0, "launched_day": 74, "sold": 11, "csat": 4.6},
    {"partner": "Partner B", "region": "NA", "workshop_day": 5, "launched_day": 61, "sold": 6, "csat": 4.2},
    {"partner": "Partner C", "region": "NA", "workshop_day": 12, "launched_day": None, "sold": 0, "csat": 3.8},
    {"partner": "Partner D", "region": "APAC", "workshop_day": 20, "launched_day": 118, "sold": 3, "csat": 4.0},
    {"partner": "Partner E", "region": "EMEA", "workshop_day": 31, "launched_day": 95, "sold": 14, "csat": 4.8},
    {"partner": "Partner F", "region": "NA", "workshop_day": 40, "launched_day": None, "sold": 0, "csat": 3.1},
    {"partner": "Partner G", "region": "APAC", "workshop_day": 52, "launched_day": None, "sold": 0, "csat": 4.4},
    {"partner": "Partner H", "region": "EMEA", "workshop_day": 58, "launched_day": 120, "sold": 0, "csat": 4.1},
]
STALLED_AFTER_D = 60
TODAY = 130


def summary() -> dict:
    rows = []
    for r in LOG:
        age = TODAY - r["workshop_day"]
        if r["launched_day"] is None:
            status = "stalled" if age > STALLED_AFTER_D else "in progress"
        else:
            status = "sold" if r["sold"] else "launched, not sold"
        rows.append({**r, "status": status, "age_d": age,
                     "days_to_launch": None if r["launched_day"] is None else r["launched_day"] - r["workshop_day"]})
    n, launched = len(rows), [r for r in rows if r["launched_day"] is not None]
    by_region = {}
    for reg in sorted({r["region"] for r in rows}):
        sub = [r for r in rows if r["region"] == reg]
        by_region[reg] = {"workshops": len(sub), "launched": sum(r["launched_day"] is not None for r in sub)}
    return {
        "rows": rows, "workshops": n, "launched": len(launched),
        "conversion_pct": round(100 * len(launched) / n, 1),
        "sold_conversion_pct": round(100 * sum(1 for r in rows if r["sold"]) / n, 1),
        "avg_days_to_launch": round(math.fsum(r["days_to_launch"] for r in launched) / len(launched), 1),
        "avg_csat": round(math.fsum(r["csat"] for r in rows) / n, 2),
        "by_region": by_region,
        "follow_ups": [f"{r['partner']}: no launch {r['age_d']} days after the workshop (csat {r['csat']})"
                       for r in rows if r["status"] == "stalled"]
                      + [f"{r['partner']}: launched but nothing sold" for r in rows if r["status"] == "launched, not sold"],
    }
