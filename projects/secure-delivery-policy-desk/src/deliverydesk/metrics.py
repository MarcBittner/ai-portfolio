from __future__ import annotations

import statistics
from typing import Any

from . import data
from .policy import simulate, tier


def coverage(cov: dict | None = None) -> dict[str, Any]:
    cov = cov or data.COVERAGE
    cells = [(r, c, s, n) for r, row in cov.items() for c, (s, n) in row.items() if s != "n/a"]
    ok = sum(s == "ok" for _, _, s, _ in cells)
    return {"applicable": len(cells), "healthy": ok, "pct": round(100 * ok / len(cells), 1),
            "integration_failures": [{"repo": r, "check": c, "note": n} for r, c, s, n in cells if s == "failing"],
            "missing": [{"repo": r, "check": c, "note": n} for r, c, s, n in cells if s == "missing"]}


def delivery_metrics(modes: dict[str, str] | None = None, active_exceptions: int = 0) -> dict[str, Any]:
    modes = modes or data.MODES
    fs = data.FINDINGS
    by_tier: dict[str, list[int]] = {"block-worthy": [], "warn-worthy": [], "low": []}
    for f in fs:
        if f["status"] in ("open", "mitigated", "exception"):
            t = tier(f)[0]
            by_tier["block-worthy" if t == "block" else "warn-worthy" if t == "warn" else "low"].append(f["age_days"])
    age = {k: {"open": len(v), "median_age_days": statistics.median(v) if v else None, "oldest_days": max(v) if v else None} for k, v in by_tier.items()}
    fixed = [f for f in fs if f["status"] == "fixed"]
    mitigated = [f for f in fs if f["status"] == "mitigated"]
    sim = simulate(modes)
    return {
        "coverage": coverage(),
        "finding_age_by_risk": age,
        "time_to_triage_h": {"median": statistics.median(f["triage_h"] for f in fs), "findings": len(fs)},
        "time_to_remediate_h": {"median": statistics.median(f["fix_h"] for f in fixed), "fixed": len(fixed)},
        "mitigated_not_fixed": [{"id": f["id"], "title": f["title"], "compensating": f["compensating"]} for f in mitigated],
        "counts": {"fixed": len(fixed), "mitigated": len(mitigated), "open": sum(f["status"] == "open" for f in fs), "excepted": sum(f["status"] == "exception" for f in fs)},
        "false_blocks": {"count": sim["false_blocks"], "of_builds": sim["builds"], "rate": sim["false_block_rate"]},
        "build_delay_min": sim["avg_delay_min"],
        "bypasses": {"total": len(data.BYPASSES), "without_exception": sum(b["exception"] is None for b in data.BYPASSES), "items": data.BYPASSES},
        "grc_evidence": [{"control": "vulnerability management: findings are triaged", "evidence": f"median {statistics.median(f['triage_h'] for f in fs)} h to triage over {len(fs)} findings"},
                         {"control": "change management: required checks cannot be bypassed silently", "evidence": f"{sum(b['exception'] is None for b in data.BYPASSES)} of {len(data.BYPASSES)} bypasses had no exception"},
                         {"control": "exception handling: time-boxed", "evidence": f"{active_exceptions} active exceptions, each with owner and expiry"},
                         {"control": "scanner coverage", "evidence": f"{coverage()['pct']}% of applicable repo/check pairs healthy"}],
    }
