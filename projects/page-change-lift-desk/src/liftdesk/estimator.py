"""Partial pooling over past measurements: a predicted gain with a range, a ranking, and predicted against actual."""
from __future__ import annotations

import math
from statistics import mean, variance

Z80 = 1.282
MIN_HISTORY = 4
HORIZON_WEEKS = 26


def predict(history: list[dict], kind: str) -> dict | None:
    """history: {type, log_effect, log_se}. None when there is nothing of this kind to learn from."""
    own = [h for h in history if h["type"] == kind]
    if not own or len(history) < MIN_HISTORY:
        return None
    effects = [h["log_effect"] for h in history]
    between = max(variance(effects) - mean(h["log_se"] ** 2 for h in history), 0.02**2)
    grand = mean(effects)
    weights = [1 / h["log_se"] ** 2 for h in own]
    type_mean = sum(w * h["log_effect"] for w, h in zip(weights, own, strict=True)) / sum(weights)
    type_var = 1 / sum(weights) + 0.02**2 / len(own)
    keep = between / (between + type_var)
    centre = grand + keep * (type_mean - grand)
    spread = math.sqrt(keep * type_var + 0.02**2)
    return {
        "gain": math.expm1(centre),
        "low": math.expm1(centre - Z80 * spread),
        "high": math.expm1(centre + Z80 * spread),
        "from": len(own),
    }


def rank(history: list[dict], actions: list[dict], value_per_click: float) -> list[dict]:
    rows = []
    for a in actions:
        p = predict(history, a["type"])
        if p is None:
            rows.append({**a, "status": "no_number", "reason": "No past measurement of this kind of change."})
            continue
        money = a["clicks_per_week"] * HORIZON_WEEKS * value_per_click
        rows.append({
            **a,
            "status": "ok",
            "from": p["from"],
            "gain_pct": round(100 * p["gain"], 1),
            "low_pct": round(100 * p["low"], 1),
            "high_pct": round(100 * p["high"], 1),
            "value": round(money * p["gain"]),
            "value_low": round(money * p["low"]),
            "value_high": round(money * p["high"]),
            "return": round(money * p["gain"] / a["cost"], 2),
        })
    return sorted(rows, key=lambda r: r.get("return", -math.inf), reverse=True)


def backtest(measured: list[dict], post_max: int) -> list[dict]:
    """Each release is predicted only from releases whose measurement had ended before it went live."""
    rows = []
    for m in measured:
        history = [h for h in measured if h["week"] + post_max <= m["week"]]
        p = predict(history, m["type"])
        if p is None:
            continue
        actual = math.expm1(m["log_effect"])
        rows.append({
            "id": m["id"],
            "type": m["type"],
            "used": [h["id"] for h in history],
            "predicted_pct": round(100 * p["gain"], 1),
            "low_pct": round(100 * p["low"], 1),
            "high_pct": round(100 * p["high"], 1),
            "actual_pct": round(100 * actual, 1),
            "inside": p["low"] <= actual <= p["high"],
            "provisional": m["provisional"],
        })
    return rows
