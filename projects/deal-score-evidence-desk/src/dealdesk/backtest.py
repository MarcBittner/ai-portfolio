"""Blind backtest: fit on the first three closed quarters, judge on the fourth."""

import itertools
import math

from . import data, scoring

_CACHE = None


def _rule_claims(deal):
    """Keeps the backtest deterministic even when a model gateway is configured."""
    return {key: found["quote"] for key, found in scoring.reader.rules_read(deal).items()}


def parts():
    global _CACHE
    if _CACHE is None:
        _CACHE = [(c, scoring.score_deal(c["deal"], ask=_rule_claims)["parts"]) for c in data.closed_deals()]
    return _CACHE


def auc(pairs):
    """Chance a won deal outscores a lost one (ties count half)."""
    wins = [s for s, won in pairs if won]
    losses = [s for s, won in pairs if not won]
    if not wins or not losses:
        return 0.5
    return sum((w > x) + 0.5 * (w == x) for w in wins for x in losses) / (len(wins) * len(losses))


def fit(rows, steps=400, rate=0.5):
    """rows: (score, stage, won). Plain gradient descent on a two-feature logistic."""
    w = [0.0, 0.0, 0.0]
    xs = [((1.0, s / 100, st / 5), won) for s, st, won in rows]
    for _ in range(steps):
        grad = [0.0, 0.0, 0.0]
        for x, won in xs:
            err = 1 / (1 + math.exp(-sum(a * b for a, b in zip(w, x)))) - won
            grad = [g + err * v for g, v in zip(grad, x)]
        w = [a - rate * g / len(xs) for a, g in zip(w, grad)]
    return (w[0], w[1] / 100, w[2] / 5)


def evaluate(weights):
    train = [(scoring.combine(p, weights), c["deal"]["stage"], c["won"]) for c, p in parts() if c["quarter"] != "Q4"]
    held = [(c, scoring.combine(p, weights)) for c, p in parts() if c["quarter"] == "Q4"]
    calibration = fit(train)
    probs = [(scoring.probability(s, c["deal"]["stage"], calibration), c) for c, s in held]
    commits = [c for _, c in probs if c["deal"]["forecast_category"] == "Commit"]
    called = [c for p, c in probs if p >= 0.5]
    return {
        "weights": weights,
        "calibration": calibration,
        "train_auc": round(auc([(s, won) for s, _, won in train]), 3),
        "held_out": {
            "deals": len(held),
            "won": sum(c["won"] for c, _ in held),
            "auc": round(auc([(s, c["won"]) for c, s in held]), 3),
            "brier": round(sum((p - c["won"]) ** 2 for p, c in probs) / len(probs), 3),
            "rep_commit": {"called": len(commits), "won": sum(c["won"] for c in commits)},
            "agent_call": {"called": len(called), "won": sum(c["won"] for c in called)},
        },
    }


def tune():
    """Grid search on the first three quarters only; the fourth is never seen while choosing."""
    best = None
    train = [(c, p) for c, p in parts() if c["quarter"] != "Q4"]
    for h, q, v in itertools.product(range(1, 8), repeat=3):
        t = 10 - h - q - v
        if t < 1:
            continue
        weights = {"hygiene": h / 10, "qualification": q / 10, "conversation": v / 10, "technical": t / 10}
        score = auc([(scoring.combine(p, weights), c["won"]) for c, p in train])
        if best is None or score > best[0]:
            best = (score, weights)
    return best[1]
