"""Error budget arithmetic, the Prometheus rules that would page on it, and the money an incident wasted."""

from __future__ import annotations

from statistics import mean
from typing import Any

from .telemetry import SLO_SPINUP_MIN, SLO_SUCCESS, Incident

BUDGET = (100 - SLO_SUCCESS) / 100
BUDGET_MINUTES_30D = 30 * 24 * 60 * BUDGET
FAILED_BUILD_USD = 1.80
ORPHAN_RANGE_USD_H = 3.40


def waste(inc: Incident, region: str) -> dict[str, Any]:
    """Spend with no trainee value from the onset on: partial builds that were thrown away, and
    expired ranges still running above the normal backlog."""
    t0 = max(0, inc.t0 - 5)
    fails = sum(b * e / 100 for b, e in zip(inc.series[("builds_pm", region)][t0:], inc.series[("fail_pct", region)][t0:], strict=True))
    base = mean(inc.series[("orphans", region)][5:45])
    extra = sum(max(0.0, o - base) for o in inc.series[("orphans", region)][t0:])
    failed_usd = fails * FAILED_BUILD_USD
    orphan_usd = extra / 60 * ORPHAN_RANGE_USD_H
    return {"failed_builds": round(fails), "failed_build_usd": round(failed_usd, 2),
            "orphan_range_hours": round(extra / 60, 1), "orphan_usd": round(orphan_usd, 2),
            "total_usd": round(failed_usd + orphan_usd, 2)}


def summary(inc: Incident, region: str) -> dict[str, Any]:
    err = inc.series[("fail_pct", region)]
    spin = inc.series[("spinup_min", region)]
    burn_5m = mean(err[-5:]) / 100 / BUDGET
    burn_1h = mean(err[-60:]) / 100 / BUDGET
    used = sum(e / 100 for e in err[inc.t0 - 5:])
    return {
        "objective": f"{SLO_SUCCESS}% of range builds succeed over 30 days; p95 spin-up under {SLO_SPINUP_MIN:g} min",
        "region": region,
        "burn_5m": round(burn_5m, 1),
        "burn_1h": round(burn_1h, 1),
        "peak_burn": round(max(err) / 100 / BUDGET, 1),
        "pages": burn_5m >= 14.4 and burn_1h >= 14.4,
        "budget_minutes_30d": round(BUDGET_MINUTES_30D, 1),
        "budget_used_minutes": round(used, 2),
        "budget_used_pct": round(100 * used / BUDGET_MINUTES_30D, 1),
        "minutes_over_spinup_slo": sum(1 for v in spin if v > SLO_SPINUP_MIN),
        "waste": waste(inc, region),
    }


def prometheus_rules() -> str:
    bad = 'result="failed"'
    out = ["groups:", "- name: range-build-slo", "  rules:"]
    for w in ("5m", "1h", "6h"):
        err = "sum(rate(range_build_total{" + bad + "}[" + w + "]))"
        tot = "sum(rate(range_build_total[" + w + "]))"
        out += [f"  - record: rangebuilder:build_failure_ratio:rate{w}", f"    expr: {err} / {tot}"]
    out += [
        "  - alert: RangeBuildFastBurn",
        f"    expr: rangebuilder:build_failure_ratio:rate1h > (14.4 * {BUDGET:.3f}) and rangebuilder:build_failure_ratio:rate5m > (14.4 * {BUDGET:.3f})",
        "    for: 2m", "    labels: {severity: page}",
        "  - alert: RangeBuildSlowBurn",
        f"    expr: rangebuilder:build_failure_ratio:rate6h > (6 * {BUDGET:.3f}) and rangebuilder:build_failure_ratio:rate1h > (6 * {BUDGET:.3f})",
        "    for: 15m", "    labels: {severity: ticket}",
        "  - alert: RangeSpinUpSlow",
        f"    expr: histogram_quantile(0.95, sum by (le) (rate(range_ready_seconds_bucket[10m]))) > {SLO_SPINUP_MIN * 60:g}",
        "    for: 3m", "    labels: {severity: page}",
    ]
    return "\n".join(out) + "\n"
