"""Multi-window burn-rate alerting on a synthetic request series (SRE workbook pattern)."""

from __future__ import annotations

SLO = 0.999
BUDGET = 1 - SLO
RULES = (("page", 14.4, 60, 5), ("page", 6.0, 360, 30), ("ticket", 1.0, 4320, 360))


def series(scenario: str) -> list[float]:
    """Error ratio per minute for the last 72 hours (4320 points), oldest first."""
    n = 4320
    base = [0.0004] * n
    if scenario == "bad_deploy":
        for i in range(n - 50, n):
            base[i] = 0.03
    elif scenario == "slow_leak":
        for i in range(n - 2880, n):
            base[i] = 0.0025
    elif scenario == "blip":
        for i in range(n - 4, n - 1):
            base[i] = 0.05
    return base


def burn(errs: list[float], minutes: int) -> float:
    window = errs[-minutes:]
    return (sum(window) / len(window)) / BUDGET


def evaluate(scenario: str) -> dict:
    errs = series(scenario)
    fired = []
    for sev, rate, long_w, short_w in RULES:
        lb, sb = burn(errs, long_w), burn(errs, short_w)
        fired.append({"severity": sev, "threshold": rate, "long_window_min": long_w, "short_window_min": short_w,
                      "long_burn": round(lb, 2), "short_burn": round(sb, 2), "fires": lb >= rate and sb >= rate})
    top = next((r["severity"] for r in fired if r["fires"] and r["severity"] == "page"), None) or next((r["severity"] for r in fired if r["fires"]), "none")
    spent = sum(errs) / len(errs) / BUDGET
    return {"scenario": scenario, "slo": SLO, "rules": fired, "action": top, "budget_burn_72h": round(spent, 2),
            "spark": [round(sum(errs[i:i + 72]) / 72 * 100, 3) for i in range(0, len(errs), 72)]}


SCENARIOS = {"healthy": "Normal traffic", "bad_deploy": "Bad deploy 50 minutes ago", "slow_leak": "Slow error leak for two days", "blip": "Three-minute blip"}
