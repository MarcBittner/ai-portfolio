"""Error budget arithmetic and the ship / canary / hold rule."""

WINDOW_DAYS = 30
# Burn rates that page: 2% of a 30 day budget in 1 hour, 5% in 6 hours.
FAST_BURN = 14.4
SLOW_BURN = 6.0
CANARY_BELOW = 0.5


def allowed_bad_minutes(target: float) -> float:
    return WINDOW_DAYS * 24 * 60 * (100 - target) / 100


def budget_left(target: float, bad_minutes: float) -> float:
    """Fraction of the 30 day budget still unspent; negative when overspent."""
    return 1 - bad_minutes / allowed_bad_minutes(target)


def burn_rate(target: float, bad_minutes: float, window_hours: float) -> float:
    return (bad_minutes / (window_hours * 60)) / ((100 - target) / 100)


def decide(target: float, bad_30d: float, bad_1h: float, fixes_reliability: bool) -> dict:
    left = budget_left(target, bad_30d)
    rate = burn_rate(target, bad_1h, 1)
    if fixes_reliability and (left <= 0 or rate >= FAST_BURN):
        return {"verdict": "canary", "reason": "Budget is under pressure, but this change fixes the cause. Ship it to 5% first with automatic rollback."}
    if rate >= FAST_BURN:
        return {"verdict": "hold", "reason": f"Burning budget {rate:.0f} times too fast over the last hour. Page on-call and hold releases."}
    if left <= 0:
        return {"verdict": "hold", "reason": "The 30 day error budget is spent. Only reliability fixes ship until it recovers."}
    if left < CANARY_BELOW or rate >= SLOW_BURN:
        return {"verdict": "canary", "reason": f"{left:.0%} of the budget is left. Ship to 5% first with automatic rollback."}
    return {"verdict": "ship", "reason": f"{left:.0%} of the budget is left and nothing is burning. Ship normally."}
