"""Error-budget gate (the slo-kit arithmetic, restated for a release window)."""
from __future__ import annotations

from .fixtures import SLO_TARGETS


def compute(snap: dict) -> dict:
    budget = round(1 - SLO_TARGETS["availability"], 6)
    error_ratio = snap["errors"] / snap["total"] if snap["total"] else 0.0
    burn = round(error_ratio / budget, 2)
    consumed = min(1.0, error_ratio / budget)
    remaining = round(1 - consumed, 4)
    avail_ok = remaining > 0
    lat_ok = snap["p95_ms"] <= SLO_TARGETS["p95_ms"]
    reasons = []
    if not avail_ok:
        reasons.append(f"error budget exhausted: {error_ratio:.4%} errors against a {budget:.2%} budget (burn {burn}x)")
    if not lat_ok:
        reasons.append(f"p95 step latency {snap['p95_ms']} ms over the {SLO_TARGETS['p95_ms']} ms target")
    return {
        "window_days": SLO_TARGETS["window_days"], "requests": snap["total"], "errors": snap["errors"],
        "availability_slo": SLO_TARGETS["availability"], "error_ratio": round(error_ratio, 6),
        "error_budget": budget, "burn_rate": burn, "budget_remaining": remaining,
        "p95_ms": snap["p95_ms"], "p95_target_ms": SLO_TARGETS["p95_ms"],
        "availability_ok": avail_ok, "latency_ok": lat_ok, "passed": avail_ok and lat_ok, "reasons": reasons,
    }
