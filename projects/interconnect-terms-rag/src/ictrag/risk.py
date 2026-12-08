"""Time-to-slip model: gradient boosting on a discrete-time hazard, so unfinished (censored)
projects still count. Trained on synthetic history; the numbers illustrate the method only."""

import math
import random
from datetime import date
from functools import lru_cache

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

HORIZON = 18
FEATURES = ["capacity_mw", "upgrade_cost_per_mw_k", "restudies", "queue_age_years", "long_lead_transformer"]


def synth(n: int, seed: int) -> list[tuple[list[float], int, bool]]:
    """(features, month of slip or of censoring, slipped)."""
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        x = [rng.uniform(20, 400), rng.lognormvariate(4.3, 0.6), min(int(rng.expovariate(1.1)), 4),
             rng.uniform(1, 7), int(rng.random() < 0.35)]
        z = -4.1 + 0.004 * x[1] + 0.45 * x[2] + 0.12 * x[3] + 0.8 * x[4] + 0.001 * x[0]
        h = 1 / (1 + math.exp(-z))
        slip = next((m for m in range(1, HORIZON + 1) if rng.random() < h), None)
        seen = rng.randint(3, 36)
        month = min(slip or HORIZON, seen, HORIZON)
        rows.append((x, month, slip is not None and slip <= seen))
    return rows


def person_months(rows):
    X, y = [], []
    for x, month, slipped in rows:
        for m in range(1, month + 1):
            X.append([*x, m])
            y.append(int(slipped and m == month))
    return np.array(X), np.array(y)


@lru_cache(maxsize=1)
def fitted():
    train, test = synth(3000, 1), synth(1000, 2)
    model = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=120, min_samples_leaf=100,
                                           random_state=0, early_stopping=False)
    model.fit(*person_months(train))
    return model, evaluate(model, train, test)


def curve(model, x: list[float]) -> list[float]:
    """P(slipped by month m) for m = 1..HORIZON."""
    h = model.predict_proba(np.array([[*x, m] for m in range(1, HORIZON + 1)]))[:, 1]
    return [float(v) for v in 1 - np.cumprod(1 - h)]


def evaluate(model, train, test, month: int = 6) -> dict:
    """Brier score at `month` on projects whose status at that month is known, against the base rate."""
    def known(rows):
        return [(x, slipped and m <= month) for x, m, slipped in rows if slipped or m >= month]

    held = known(test)
    base = sum(y for _, y in known(train)) / len(known(train))
    X = np.array([[*x, m] for x, _ in held for m in range(1, month + 1)])
    h = model.predict_proba(X)[:, 1].reshape(len(held), month)
    p = 1 - np.prod(1 - h, axis=1)
    y = np.array([float(v) for _, v in held])
    order = np.argsort(p)
    bins = [{"predicted": round(float(p[i].mean()), 2), "observed": round(float(y[i].mean()), 2), "n": len(i)}
            for i in np.array_split(order, 5)]
    return {"month": month, "holdout": len(held), "brier_model": round(float(np.mean((p - y) ** 2)), 4),
            "brier_base_rate": round(float(np.mean((base - y) ** 2)), 4), "calibration": bins}


def assess(ic_cod: str, guaranteed: str, outside: str, damages_per_mw_day: float, project: list[float]) -> dict:
    model, report = fitted()
    margin = (date.fromisoformat(guaranteed) - date.fromisoformat(ic_cod)).days
    walk = (date.fromisoformat(outside) - date.fromisoformat(ic_cod)).days
    c = curve(model, project)
    mw = project[0]
    # P(slip happens in month m), slip length taken as m months; mass beyond the horizon is counted at the horizon.
    mass = [c[0], *[c[i] - c[i - 1] for i in range(1, HORIZON)]]
    outcomes = [(0, 1 - c[-1]), *[(round(30.4 * (i + 1)), p) for i, p in enumerate(mass)]]
    p_late = sum(p for days, p in outcomes if days > margin)
    p_walk = sum(p for days, p in outcomes if days > walk)
    expected = sum(p * max(days - margin, 0) * damages_per_mw_day * mw for days, p in outcomes)
    if margin < 0:
        action = "escalate: the signed milestone is already past the offtake deadline"
    elif p_late >= 0.2:
        action = "route to an expert: material chance of paying delay damages"
    else:
        action = "no action: monitor"
    return {"margin_days": margin, "p_miss_guaranteed_cod": round(p_late, 2), "p_past_outside_date": round(p_walk, 2),
            "expected_damages_usd": round(expected, -3), "action": action,
            "curve": [round(v, 3) for v in c], "model_eval": report}


# Synthetic market distributions, (mean, standard deviation).
MARKET = {"rent": (950, 220, "$/acre/yr"), "escalator": (2.1, 0.35, "%/yr"), "delay_damages": (180, 45, "$/MW/day"),
          "price": (52, 9, "$/MWh")}


def benchmark(key: str, value: float) -> dict:
    mean, sd, unit = MARKET[key]
    pct = round(100 * 0.5 * (1 + math.erf((value - mean) / (sd * math.sqrt(2)))))
    return {"key": key, "value": value, "unit": unit, "percentile": pct, "market_median": mean,
            "outlier": pct >= 85 or pct <= 15}
