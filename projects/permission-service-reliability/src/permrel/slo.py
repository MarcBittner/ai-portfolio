"""Error budget arithmetic and the Prometheus rules that would page on it."""

from __future__ import annotations

from statistics import mean
from typing import Any

from .telemetry import SLO_AVAILABILITY, SLO_P99_MS, Incident

BUDGET = (100 - SLO_AVAILABILITY) / 100
BUDGET_MINUTES_30D = 30 * 24 * 60 * BUDGET


def summary(inc: Incident, region: str) -> dict[str, Any]:
    err = inc.series[("err_pct", region)]
    p99 = inc.series[("p99_ms", region)]
    burn_5m = mean(err[-5:]) / 100 / BUDGET
    burn_1h = mean(err[-60:]) / 100 / BUDGET
    used = sum(e / 100 for e in err[inc.t0 - 5:])
    return {
        "objective": f"{SLO_AVAILABILITY}% of checks succeed over 30 days; p99 under {SLO_P99_MS:g} ms",
        "region": region,
        "burn_5m": round(burn_5m, 1),
        "burn_1h": round(burn_1h, 1),
        "peak_burn": round(max(err) / 100 / BUDGET, 1),
        "pages": burn_5m >= 14.4 and burn_1h >= 14.4,
        "budget_minutes_30d": round(BUDGET_MINUTES_30D, 1),
        "budget_used_minutes": round(used, 2),
        "budget_used_pct": round(100 * used / BUDGET_MINUTES_30D, 1),
        "minutes_over_latency_slo": sum(1 for v in p99 if v > SLO_P99_MS),
    }


def prometheus_rules() -> str:
    sel = 'method="CheckPermission"'
    bad = 'grpc_code=~"Unavailable|DeadlineExceeded|Internal"'
    out = ["groups:", "- name: check-slo", "  rules:"]
    for w in ("5m", "1h", "6h"):
        err = "sum(rate(grpc_server_handled_total{" + sel + "," + bad + "}[" + w + "]))"
        tot = "sum(rate(grpc_server_handled_total{" + sel + "}[" + w + "]))"
        out += [f"  - record: permsvc:check_error_ratio:rate{w}", f"    expr: {err} / {tot}"]
    out += [
        "  - alert: CheckErrorBudgetFastBurn",
        f"    expr: permsvc:check_error_ratio:rate1h > (14.4 * {BUDGET:.4f}) and permsvc:check_error_ratio:rate5m > (14.4 * {BUDGET:.4f})",
        "    for: 2m", "    labels: {severity: page}",
        "  - alert: CheckErrorBudgetSlowBurn",
        f"    expr: permsvc:check_error_ratio:rate6h > (6 * {BUDGET:.4f}) and permsvc:check_error_ratio:rate1h > (6 * {BUDGET:.4f})",
        "    for: 15m", "    labels: {severity: ticket}",
        "  - alert: CheckLatencyP99High",
        f"    expr: histogram_quantile(0.99, sum by (le) (rate(grpc_server_handling_seconds_bucket{{{sel}}}[5m]))) > {SLO_P99_MS / 1000:g}",
        "    for: 3m", "    labels: {severity: page}",
    ]
    return "\n".join(out) + "\n"
