"""Multiwindow, multi-burn-rate alerting (Google SRE Workbook, "Alerting on SLOs", ch. 5).

The same table drives the rendered Prometheus rules and the in-page evaluator.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Window:
    name: str
    minutes: int


@dataclass(frozen=True)
class Policy:
    severity: str
    factor: float
    long: Window
    short: Window


M5, M30, H1, H6, D3 = (Window("5m", 5), Window("30m", 30), Window("1h", 60), Window("6h", 360), Window("3d", 4320))
POLICIES = (Policy("page", 14.4, H1, M5), Policy("page", 6.0, H6, M30), Policy("ticket", 1.0, D3, H6))
SPAN = D3.minutes

# name -> (brand, title, background error ratio, [(start minutes ago, end minutes ago, ratio)], expected)
SCENARIOS = {
    "payment-outage": ("tilebox-photo", "Payment provider timeouts after a deploy", 0.0002,
                       [(25, 0, 0.12)], "page"),
    "upload-brownout": ("inkwell-cards", "Photo upload path degrading for hours", 0.0002,
                        [(240, 0, 0.009)], "page"),
    "slow-leak": ("acorn-invites", "Small error rate that never goes away", 0.0016, [], "ticket"),
    "short-blip": ("tilebox-photo", "Three-minute blip, already recovered", 0.0002, [(43, 40, 0.10)], "none"),
    "quiet-peak": ("inkwell-cards", "Holiday traffic peak, healthy", 0.0004, [], "none"),
}


def series(background: float, bursts: list[tuple[int, int, float]]) -> list[float]:
    """Per-minute error ratio, oldest first."""
    out = [background] * SPAN
    for start, end, ratio in bursts:
        for ago in range(end, start):
            out[SPAN - 1 - ago] = ratio
    return out


def rate(values: list[float], window: Window) -> float:
    return math.fsum(values[-window.minutes:]) / window.minutes


def evaluate(values: list[float], slo: float) -> dict:
    budget = (100 - slo) / 100
    checks = []
    for p in POLICIES:
        long_burn, short_burn = rate(values, p.long) / budget, rate(values, p.short) / budget
        checks.append({"severity": p.severity, "factor": p.factor, "long": p.long.name, "short": p.short.name,
                       "long_burn": round(long_burn, 1), "short_burn": round(short_burn, 1),
                       "firing": long_burn > p.factor and short_burn > p.factor})
    severity = next((c["severity"] for c in checks if c["firing"]), "none")
    spent = math.fsum(values) / (budget * 30 * 24 * 60)
    return {"severity": severity, "checks": checks, "budget_spent_pct": round(spent * 100, 1)}


def run(name: str, slo: float = 99.9) -> dict:
    brand, title, background, bursts, expected = SCENARIOS[name]
    values = series(background, bursts)
    hours = [round(math.fsum(values[i:i + 60]) / 60 * 100, 3) for i in range(SPAN - 48 * 60, SPAN, 60)]
    return {"name": name, "brand": brand, "title": title, "slo": slo, "expected": expected,
            "hourly_error_pct": hours, **evaluate(values, slo)}
