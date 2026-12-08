"""Marketing-mix model: adstock + saturation per channel, chosen on a holdout, intervals by residual bootstrap."""

from __future__ import annotations

import itertools
import math

import numpy as np

WEEKS = 104
HOLDOUT = 13
DECAYS = (0.0, 0.3, 0.6, 0.8)
HALF_MULT = (0.5, 1.0, 2.0)
TRUTH = {
    "video": dict(beta=75_000, decay=0.6, half=22_000),
    "search": dict(beta=40_000, decay=0.2, half=20_000),
    "social": dict(beta=28_000, decay=0.3, half=12_000),
}
LABELS = {"video": "Streaming video", "search": "Paid search", "social": "Paid social"}


def adstock(x: np.ndarray, decay: float) -> np.ndarray:
    out = np.zeros_like(x, dtype=float)
    carry = 0.0
    for i, v in enumerate(x):
        carry = v + decay * carry
        out[i] = carry
    return out


def make_series(seed: int) -> dict:
    rng = np.random.default_rng(seed)
    t = np.arange(WEEKS)
    season = 0.18 * np.sin(2 * np.pi * t / 52) + 0.08 * np.cos(2 * np.pi * t / 52)
    demand = 1 + season + 0.001 * t
    flight = np.zeros(WEEKS)
    for start in rng.choice(np.arange(0, WEEKS - 8, 12), size=6, replace=False):
        flight[start : start + int(rng.integers(4, 9))] = 1
    spend = {
        "video": flight * rng.uniform(18_000, 32_000, WEEKS),
        "search": 18_000 * demand * rng.uniform(0.8, 1.2, WEEKS),
        "social": rng.uniform(5_000, 18_000, WEEKS),
    }
    rev = 600_000 * demand + rng.normal(0, 8_000, WEEKS)
    contrib = {}
    for c, p in TRUTH.items():
        a = adstock(spend[c], p["decay"])
        contrib[c] = p["beta"] * a / (a + p["half"])
        rev = rev + contrib[c]
    return {"revenue": rev, "spend": spend, "true_contrib": contrib}


def _controls() -> np.ndarray:
    t = np.arange(WEEKS)
    return np.column_stack([np.ones(WEEKS), t, np.sin(2 * np.pi * t / 52), np.cos(2 * np.pi * t / 52)])


def _sat(a: np.ndarray, half: float) -> np.ndarray:
    return a / (a + half)


def _design(spend: dict, params: dict) -> np.ndarray:
    cols = [_sat(adstock(spend[c], p[0]), p[1]) for c, p in params.items()]
    return np.column_stack([_controls(), *cols])


def _solve(X: np.ndarray, y: np.ndarray, n_ctl: int) -> np.ndarray:
    active = list(range(X.shape[1]))
    while True:
        beta, *_ = np.linalg.lstsq(X[:, active], y, rcond=None)
        bad = [k for k, j in zip(range(len(active)), active, strict=True) if j >= n_ctl and beta[k] < 0]
        if not bad:
            full = np.zeros(X.shape[1])
            full[active] = beta
            return full
        active.pop(bad[0])


def _grid(spend: dict, ch: str) -> list[tuple[float, float]]:
    out = []
    for d, m in itertools.product(DECAYS, HALF_MULT):
        a = adstock(spend[ch], d)
        out.append((d, float(m * a.mean())))
    return out


def fit(series: dict) -> dict:
    spend, y = series["spend"], series["revenue"]
    chans = list(spend)
    n_ctl = 4
    params = {c: _grid(spend, c)[4] for c in chans}

    def holdout_err(p: dict) -> float:
        X = _design(spend, p)
        b = _solve(X[:-HOLDOUT], y[:-HOLDOUT], n_ctl)
        return float(np.mean(np.abs(X[-HOLDOUT:] @ b - y[-HOLDOUT:]) / y[-HOLDOUT:]))

    for _ in range(2):
        for c in chans:
            best = min(_grid(spend, c), key=lambda g, c=c: holdout_err({**params, c: g}))
            params[c] = best
    X = _design(spend, params)
    beta = _solve(X, y, n_ctl)
    resid = y - X @ beta
    return {"params": params, "beta": beta, "X": X, "y": y, "resid": resid, "spend": spend,
            "holdout_mape": holdout_err(params), "n_ctl": n_ctl}


def _weekly_effect(beta_c: float, d: float, h: float, s: float) -> float:
    x = s / (1 - d)
    return beta_c * x / (x + h)


def _marginal(beta_c: float, d: float, h: float, s: float) -> float:
    x = s / (1 - d)
    return beta_c * h / (x + h) ** 2 / (1 - d)


def _reallocate(model_beta: np.ndarray, params: dict, current: dict) -> dict:
    chans = list(current)
    total = sum(current.values())
    step = 0.01 * total
    new = dict(current)

    def mroas(c, s):
        d, h = params[c]
        return _marginal(model_beta[4 + chans.index(c)], d, h, s)

    for _ in range(60):
        movable_to = [c for c in chans if new[c] < 1.5 * current[c]]
        movable_from = [c for c in chans if new[c] - step > 0.5 * current[c]]
        if not movable_to or not movable_from:
            break
        to = max(movable_to, key=lambda c: mroas(c, new[c]))
        frm = min(movable_from, key=lambda c: mroas(c, new[c]))
        if to == frm or mroas(to, new[to]) <= mroas(frm, new[frm]):
            break
        new[to] += step
        new[frm] -= step
    return new


def _total(beta: np.ndarray, params: dict, alloc: dict) -> float:
    return math.fsum(_weekly_effect(beta[4 + i], *params[c], alloc[c]) for i, c in enumerate(alloc))


def analyze(series: dict, boots: int = 60, seed: int = 3) -> dict:
    m = fit(series)
    params, beta = m["params"], m["beta"]
    chans = list(params)
    current = {c: float(np.mean(m["spend"][c][-26:])) for c in chans}
    plan = _reallocate(beta, params, current)
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(boots):
        yb = m["X"] @ beta + rng.choice(m["resid"], size=len(m["y"]))
        draws.append(_solve(m["X"], yb, m["n_ctl"]))
    rows = []
    for i, c in enumerate(chans):
        d, h = params[c]
        contrib = beta[4 + i] * _sat(adstock(m["spend"][c], d), h)
        total_spend = float(m["spend"][c].sum())
        mr = [_marginal(b[4 + i], d, h, current[c]) for b in draws]
        rows.append({
            "channel": c, "label": LABELS[c], "decay": d, "weekly_spend": current[c],
            "roas": float(contrib.sum() / total_spend), "contribution": float(contrib.sum()),
            "mroas": float(_marginal(beta[4 + i], d, h, current[c])),
            "mroas_ci": (float(np.percentile(mr, 5)), float(np.percentile(mr, 95))),
            "curve": [(s, float(_weekly_effect(beta[4 + i], d, h, s))) for s in
                      np.linspace(0, 2 * current[c], 21).tolist()],
            "plan_spend": plan[c],
        })
    gain = _total(beta, params, plan) - _total(beta, params, current)
    gains = [_total(b, params, plan) - _total(b, params, current) for b in draws]
    return {
        "channels": rows, "gain_weekly": float(gain),
        "gain_ci": (float(np.percentile(gains, 5)), float(np.percentile(gains, 95))),
        "p_gain_positive": float(np.mean(np.array(gains) > 0)),
        "holdout_mape": m["holdout_mape"],
        "weekly": {"revenue": m["y"].tolist(), "fitted": (m["X"] @ beta).tolist()},
        "weeks": WEEKS, "holdout_weeks": HOLDOUT,
    }


def true_roas(series: dict) -> dict:
    return {c: float(series["true_contrib"][c].sum() / series["spend"][c].sum()) for c in TRUTH}
