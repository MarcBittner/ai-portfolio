from __future__ import annotations

from typing import Any

SLO = 0.999
STEPS = [5, 25, 50, 100]


def burn_rate(error_rate: float, slo: float = SLO) -> float:
    return error_rate / (1 - slo)


def decide(step: int, err_5m: float, err_1h: float, p95_ms: float, budget_left: float, p95_limit_ms: float = 400) -> dict[str, Any]:
    fast, slow = burn_rate(err_5m), burn_rate(err_1h)
    reasons: list[str] = []
    if fast >= 14.4 and slow >= 14.4:
        action = "rollback"
        reasons.append(f"burn {fast:.1f}x (5m) and {slow:.1f}x (1h) both over 14.4x: the 30-day budget would be gone in about two days")
    elif budget_left <= 0.1:
        action = "hold"
        reasons.append(f"only {budget_left:.0%} of the error budget is left: freeze risky releases")
    elif fast >= 6 or p95_ms > p95_limit_ms:
        action = "hold"
        if fast >= 6:
            reasons.append(f"short-window burn {fast:.1f}x is over 6x")
        if p95_ms > p95_limit_ms:
            reasons.append(f"p95 {p95_ms:.0f} ms is over the {p95_limit_ms} ms limit")
    else:
        nxt = next((s for s in STEPS if s > step), None)
        action = "promote" if nxt else "complete"
        reasons.append(f"burn {fast:.1f}x (5m), {slow:.1f}x (1h), p95 {p95_ms:.0f} ms, {budget_left:.0%} budget left: within limits")
        step = nxt or step
    return {"action": action, "traffic_percent": 0 if action == "rollback" else step, "burn_5m": round(fast, 2), "burn_1h": round(slow, 2), "reasons": reasons}


SCENARIOS = {
    "healthy": {"step": 5, "err_5m": 0.0004, "err_1h": 0.0003, "p95_ms": 210, "budget_left": 0.82},
    "slow-leak": {"step": 25, "err_5m": 0.008, "err_1h": 0.003, "p95_ms": 380, "budget_left": 0.55},
    "bad-deploy": {"step": 50, "err_5m": 0.03, "err_1h": 0.02, "p95_ms": 900, "budget_left": 0.4},
    "budget-spent": {"step": 25, "err_5m": 0.0006, "err_1h": 0.0005, "p95_ms": 230, "budget_left": 0.06},
}
