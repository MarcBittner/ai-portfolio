"""Thirty days of synthetic closed incidents plus the ones raised in this session. All numbers are computed."""
from __future__ import annotations

from math import fsum

from .spec import PERMANENT_FIX, PRIORITY_SLA

SEED = [
    # (day_ago, source, cause, priority, tier, first_response_min, resolve_min)
    (29, "Pharmacy A", "schema_drift", "P2", "premier", 20, 300), (27, "Pharmacy A", "volume_drop", "P2", "standard", 50, 400),
    (26, "Hub B", "phi_in_free_text", "P1", "premier", 5, 100), (25, "Payer C", "code_quality", "P3", "standard", 100, 1500),
    (24, "Pharmacy A", "schema_drift", "P2", "premier", 25, 200), (22, "Hub B", "volume_drop", "P2", "standard", 90, 700),
    (21, "Pharmacy D", "duplicate_replay", "P3", "standard", 120, 900), (20, "Pharmacy A", "schema_drift", "P2", "premier", 15, 180),
    (19, "Payer C", "code_quality", "P3", "standard", 300, 2000), (18, "Hub B", "phi_in_free_text", "P1", "premier", 6, 130),
    (17, "Pharmacy D", "duplicate_replay", "P3", "standard", 60, 600), (15, "Pharmacy A", "schema_drift", "P2", "standard", 70, 500),
    (14, "Payer C", "code_quality", "P3", "standard", 80, 1200), (13, "Hub E", "empty_file", "P1", "premier", 10, 90),
    (12, "Pharmacy D", "duplicate_replay", "P3", "standard", 200, 1000), (10, "Hub B", "volume_drop", "P2", "standard", 40, 300),
    (9, "Pharmacy A", "schema_drift", "P2", "premier", 20, 250), (8, "Payer C", "code_quality", "P3", "standard", 500, 2500),
    (7, "Hub B", "phi_in_free_text", "P1", "premier", 7, 110), (5, "Pharmacy D", "volume_drop", "P2", "standard", 50, 440),
    (4, "Pharmacy A", "schema_drift", "P2", "standard", 45, 400), (3, "Payer C", "code_quality", "P3", "standard", 150, 1300),
]


def _sla(pri: str, tier: str) -> tuple[float, float]:
    fr, res = PRIORITY_SLA[pri]
    f = 0.5 if tier == "premier" else 1.0
    return fr * f, res * f


def _rows(extra: list[dict]) -> list[dict]:
    out = []
    for day, src, cause, pri, tier, fr, res in SEED:
        tf, tr = _sla(pri, tier)
        out.append({"source": src, "cause": cause, "priority": pri, "met": fr <= tf and res <= tr,
                    "resolve_min": res, "open": False, "age_days": day})
    for e in extra:
        out.append({"source": e["source"], "cause": e["cause"], "priority": e["priority"], "met": True,
                    "resolve_min": 0, "open": True, "age_days": 0})
    return out


def metrics(extra: list[dict]) -> dict:
    rows = _rows(extra)
    closed = [r for r in rows if not r["open"]]
    met = sum(r["met"] for r in closed)
    by_cause: dict[tuple[str, str], int] = {}
    for r in rows:
        by_cause[(r["source"], r["cause"])] = by_cause.get((r["source"], r["cause"]), 0) + 1
    recurring = [
        {"source": s, "cause": c, "count": n, "fix": PERMANENT_FIX[c]}
        for (s, c), n in sorted(by_cause.items(), key=lambda kv: (-kv[1], kv[0])) if n >= 3 and c != "clean"
    ]
    weekly = [sum(1 for r in rows if w * 7 <= r["age_days"] < (w + 1) * 7) for w in range(4, -1, -1)]
    return {
        "incidents": len(rows), "closed": len(closed), "open": len(rows) - len(closed),
        "sla_attainment_pct": round(100 * met / len(closed), 1),
        "mean_resolve_min": round(fsum(r["resolve_min"] for r in closed) / len(closed)),
        "weekly_volume": weekly, "recurring": recurring,
        "support_load_share_pct": round(100 * sum(n["count"] for n in recurring) / len(rows), 1),
    }
