"""Logistic ranker, its offline scores and the drift measure."""

import numpy as np

FEATURES = ["distance_gap_mi", "gain_gap_kft", "high_point_kft", "above_snow_kft", "dog_blocked"]


def train(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Newton steps with a small ridge; a column that never varied in training keeps a zero weight."""
    a = np.hstack([np.ones((len(x), 1)), x])
    w = np.zeros(a.shape[1])
    ridge = np.eye(a.shape[1])
    for _ in range(12):
        p = 1 / (1 + np.exp(-a @ w))
        hess = a.T @ (a * (p * (1 - p))[:, None]) + ridge
        w += np.linalg.solve(hess, a.T @ (y - p) - ridge @ w)
    return w


def scores(w: np.ndarray, x: np.ndarray) -> np.ndarray:
    return w[0] + x @ w[1:]


def hit_rate(w: np.ndarray, x: np.ndarray, y: np.ndarray, members: np.ndarray, top: int = 2) -> float:
    """Share of each member's top-ranked trails that they went on to hike."""
    order = np.lexsort((-scores(w, x), members))
    m = members[order]
    first = np.r_[True, m[1:] != m[:-1]]
    rank = np.arange(len(m)) - np.maximum.accumulate(np.where(first, np.arange(len(m)), 0))
    return float(y[order][rank < top].mean())


def psi(expected: np.ndarray, actual: np.ndarray) -> float:
    """Population stability index; 0.2 and above is the usual mark for a shift worth acting on."""
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, 11)))
    cuts = edges[1:-1] if len(edges) > 2 else np.array([edges[0] + 1e-9])
    e = np.bincount(np.searchsorted(cuts, expected, side="right"), minlength=len(cuts) + 1) / len(expected)
    a = np.bincount(np.searchsorted(cuts, actual, side="right"), minlength=len(cuts) + 1) / len(actual)
    e, a = np.clip(e, 1e-4, None), np.clip(a, 1e-4, None)
    return float(((a - e) * np.log(a / e)).sum())
