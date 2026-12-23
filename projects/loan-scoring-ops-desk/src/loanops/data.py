"""Invented borrowers and mobile-money events. Times are minutes; 0 is the start of the replayed hour."""
import numpy as np

MARKETS = ("Kenya", "Mexico", "Philippines", "India")
DAY = 1440
FEATURES = ("topups_1h", "topup_value_24h", "failed_debits_1h", "repaid_on_time_90d", "days_on_book", "amount")


def borrowers(n, seed):
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        health = float(rng.beta(3, 2))
        out.append({
            "id": f"B-{seed % 100:02d}{i:04d}",
            "market": MARKETS[int(rng.integers(len(MARKETS)))],
            "health": health,
            "stress": bool(rng.random() < 0.55 * (1 - health) + 0.05),
            "days_on_book": int(rng.gamma(2, 90)) + 1,
            "amount": int(rng.choice([20, 35, 50, 80, 120])),
            "repaid_on_time_90d": int(rng.binomial(6, 0.35 + 0.6 * health)),
            "decide_at": float(rng.uniform(0, 60)),
        })
    return out


def events(people, seed):
    """(borrower id, kind, event time, value). Stress shows as failed debits in the hour before applying."""
    rng = np.random.default_rng(seed + 1)
    out = []
    for p in people:
        t = p["decide_at"]
        for _ in range(int(rng.poisson(1 + 5 * p["health"]))):
            out.append((p["id"], "topup", t - float(rng.uniform(0, DAY)), float(rng.gamma(2, 4 + 6 * p["health"]))))
        for _ in range(int(rng.poisson(1.2 * p["health"]))):
            out.append((p["id"], "topup", t - float(rng.uniform(1, 55)), float(rng.gamma(2, 6))))
        if p["stress"]:
            for _ in range(1 + int(rng.poisson(1.8))):
                out.append((p["id"], "failed_debit", t - float(rng.uniform(1, 40)), 0.0))
    return out


def default_probability(p):
    z = 0.3 - 3.0 * p["health"] + 2.4 * p["stress"] - 0.12 * p["repaid_on_time_90d"] + 0.008 * p["amount"]
    return 1 / (1 + np.exp(-z))
