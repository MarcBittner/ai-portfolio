"""Seeded synthetic usage: 4 cost centres x 3 models x 75 days. No customer or card data."""

import random
from datetime import date, timedelta

TODAY = date(2026, 12, 17)
MONTH_START = date(2026, 12, 1)
MONTH_END = date(2026, 12, 31)
SCALE = 19

PRICES = {  # USD per 1M tokens (input, output)
    "frontier-large": (5.00, 25.00),
    "standard-mid": (1.00, 5.00),
    "small-fast": (0.20, 1.00),
}

TEAMS = {
    "payments-core": {"gl": "6410-PAY", "budget": 2500, "owner": "dana.k", "shared": False},
    "risk-fraud": {"gl": "6420-RSK", "budget": 6500, "owner": "li.w", "shared": False},
    "merchant-onboarding": {"gl": "6430-MOB", "budget": 600, "owner": "sam.t", "shared": False},
    "platform-shared": {"gl": "6490-PLT", "budget": 800, "owner": "ari.m", "shared": True},
}

# per-day input tokens (millions), output ratio, model mix, growth per day
PROFILE = {
    "payments-core": (1.6, 0.20, {"standard-mid": 0.7, "small-fast": 0.3}, 0.004),
    "risk-fraud": (1.1, 0.15, {"frontier-large": 0.3, "standard-mid": 0.5, "small-fast": 0.2}, 0.012),
    "merchant-onboarding": (0.5, 0.25, {"standard-mid": 0.6, "small-fast": 0.4}, 0.002),
    "platform-shared": (0.9, 0.18, {"standard-mid": 0.5, "small-fast": 0.5}, 0.0),
}


def cost(model: str, tin: float, tout: float) -> float:
    pi, po = PRICES[model]
    return tin / 1e6 * pi + tout / 1e6 * po


def generate() -> list[dict]:
    rng = random.Random(20261217)
    rows = []
    d = TODAY - timedelta(days=74)
    n = 0
    while d <= TODAY:
        for team, (base, ratio, mix, growth) in PROFILE.items():
            level = base * (1 + growth * n) * (0.9 + 0.2 * rng.random())
            if team == "risk-fraud" and d >= TODAY - timedelta(days=9):
                level *= 1.9
            for model, share in mix.items():
                tin = level * share * 1e6 * SCALE
                rows.append({"date": d.isoformat(), "team": team, "model": model, "tokens_in": round(tin),
                             "tokens_out": round(tin * ratio)})
        d += timedelta(days=1)
        n += 1
    return rows
