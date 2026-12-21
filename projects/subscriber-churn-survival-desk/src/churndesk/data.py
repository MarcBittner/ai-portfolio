"""Synthetic weekly-subscription panel. Hidden churn reason and hidden offer effects are what the models must recover."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

WEEKS = 26
EXPERIMENT_WEEK = 8
REASONS = ("price", "variety", "delivery", "life")
FEATURES = ("tenure", "skips_4w", "late_4w", "support_4w", "repeat_rate", "plan_size", "deal_views_4w")
OFFER_EFFECT = {"price": -1.6, "variety": -0.7, "delivery": 0.6, "life": 0.0}
MARGIN = 80.0
OFFER_COST = 6.0


@dataclass(frozen=True)
class Shift:
    name: str
    late_coef: float = 0.55
    late_rate: float = 0.0
    label: str = "No change"


SHIFTS = {
    "none": Shift("none"),
    "carrier_change": Shift("carrier_change", late_coef=1.3, late_rate=0.5, label="New delivery carrier: late boxes rise and now drive cancellations harder"),
}


def generate(seed: int, n: int, shift: Shift | None = None) -> dict:
    shift = shift or SHIFTS["none"]
    rng = np.random.default_rng(seed)
    reason = rng.choice(len(REASONS), size=n, p=[0.32, 0.28, 0.22, 0.18])
    plan = rng.choice([4, 6, 8, 10], size=n, p=[0.3, 0.35, 0.25, 0.1])
    base = rng.normal(0, 0.8, size=n)
    treated = rng.random(n) < 0.5
    route = rng.gamma(2.0, 0.5, size=n)
    rows = []
    alive = np.ones(n, bool)
    churn_week = np.full(n, WEEKS + 1)
    drift = np.zeros(n)
    for t in range(1, WEEKS + 1):
        drift = 0.85 * drift + rng.normal(0, 0.35, size=n) + 0.06 * base
        f = np.maximum(base + drift, 0)
        skips = (rng.random(n) < 1 - np.exp(-(0.2 + 0.5 * f))).astype(int)
        late = rng.poisson(route * (0.15 + shift.late_rate) + 0.9 * f * (reason == 2))
        support = rng.poisson(0.15 + 0.35 * f * (reason == 2))
        repeat = np.clip(0.3 + 0.22 * f * (reason == 1) + rng.normal(0, 0.06, n), 0, 1)
        deals = rng.poisson(0.25 + 1.4 * (reason == 0) * (0.5 + f))
        logit = -5.0 + 1.2 * skips + shift.late_coef * late + 0.6 * support + 4.5 * (repeat - 0.3) + 0.5 * (reason == 0) * f
        if t > EXPERIMENT_WEEK and t <= EXPERIMENT_WEEK + 6:
            logit = logit + np.where(treated, np.take(list(OFFER_EFFECT.values()), reason), 0.0)
        hazard = 1 / (1 + np.exp(-logit))
        died = alive & (rng.random(n) < hazard)
        idx = np.where(alive)[0]
        rows.append(np.column_stack([idx, np.full(idx.size, t), skips[idx], late[idx], support[idx], repeat[idx], plan[idx], died[idx], deals[idx]]))
        churn_week[died] = t
        alive &= ~died
    panel = np.vstack(rows)
    return {"panel": panel, "reason": reason, "plan": plan, "treated": treated, "churn_week": churn_week, "n": n}


def rolling(panel: np.ndarray, col: int) -> np.ndarray:
    out = np.zeros(len(panel))
    order = np.lexsort((panel[:, 1], panel[:, 0]))
    cid = panel[order, 0]
    val = panel[order, col]
    acc = np.zeros(len(order))
    for k in range(4):
        shifted = np.roll(val, k)
        ok = np.roll(cid, k) == cid
        ok[:k] = False
        acc += np.where(ok, shifted, 0.0)
    out[order] = acc
    return out


def feature_matrix(panel: np.ndarray) -> np.ndarray:
    skips = rolling(panel, 2)
    late = rolling(panel, 3)
    support = rolling(panel, 4)
    repeat = rolling(panel, 5) / np.minimum(panel[:, 1], 4)
    return np.column_stack([panel[:, 1], skips, late, support, repeat, panel[:, 6], rolling(panel, 8)])


def lifecycle_state(skips_4w: np.ndarray) -> np.ndarray:
    return np.where(skips_4w >= 3, 2, np.where(skips_4w >= 2, 1, 0))


STATES = ("engaged", "drifting", "lapsing", "churned")
