"""Deterministic detection. SQL computes the figures, fixed thresholds decide. No model involved."""

from __future__ import annotations

import sqlite3
from statistics import median

LATE_WASTE_MINUTES = 60

METRICS_SQL = f"""
WITH accounted AS (
  SELECT dispense_id,
         SUM(doses) AS doses,
         SUM(kind = 'wasted' AND minutes_after > {LATE_WASTE_MINUTES}) AS late_wastes
  FROM outcomes GROUP BY dispense_id)
SELECT c.id AS clinician, c.unit,
       COUNT(*) AS dispenses,
       SUM(d.doses - COALESCE(a.doses, 0)) AS unaccounted,
       SUM(d.override) AS overrides,
       CAST(ROUND(100.0 * SUM(d.override) / COUNT(*)) AS INTEGER) AS override_pct,
       SUM(COALESCE(a.late_wastes, 0)) AS late_wastes,
       SUM(d.after_discharge) AS after_discharge
FROM clinicians c
JOIN dispenses d ON d.clinician_id = c.id
LEFT JOIN accounted a ON a.dispense_id = d.id
GROUP BY c.id, c.unit ORDER BY c.id
"""

THRESHOLDS = {
    "unaccounted": "3 or more doses with no administration, waste or return record",
    "override": "override rate of 20% or more and at least 3 times the unit peer median",
    "late_waste": f"5 or more wastes recorded over {LATE_WASTE_MINUTES} minutes after dispensing",
    "after_discharge": "3 or more dispenses for a patient already discharged",
}
WEIGHT = {"unaccounted": 4, "after_discharge": 3, "late_waste": 2, "override": 1}


def metrics(conn: sqlite3.Connection) -> list[dict]:
    rows = [dict(r) for r in conn.execute(METRICS_SQL)]
    for r in rows:
        peers = [p for p in rows if p["unit"] == r["unit"] and p["clinician"] != r["clinician"]]
        r["peers"] = len(peers)
        for key in ("dispenses", "override_pct", "late_wastes", "unaccounted"):
            r[f"peer_{key}"] = round(median(p[key] for p in peers))
        base = r["peer_override_pct"]
        r["override_ratio"] = round(r["override_pct"] / base, 1) if base else 0.0
    return rows


def hits(r: dict) -> list[str]:
    out = []
    if r["unaccounted"] >= 3:
        out.append("unaccounted")
    if r["override_pct"] >= 20 and r["override_pct"] >= 3 * r["peer_override_pct"]:
        out.append("override")
    if r["late_wastes"] >= 5:
        out.append("late_waste")
    if r["after_discharge"] >= 3:
        out.append("after_discharge")
    return out


def cases(conn: sqlite3.Connection) -> list[dict]:
    out = [{**r, "rules": hits(r)} for r in metrics(conn)]
    for c in out:
        c["score"] = sum(WEIGHT[k] for k in c["rules"])
    return sorted(out, key=lambda c: (-c["score"], -c["dispenses"], c["clinician"]))
