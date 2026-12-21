from __future__ import annotations

import numpy as np

K = 4
MARGIN = 0.012
START = np.array([0.05, 0.05])
GOAL = np.array([0.95, 0.95])
GRID = np.stack(np.meshgrid(np.linspace(0, 1, 21), np.linspace(0, 1, 21)), -1).reshape(-1, 2)
N_CANDIDATES = len(GRID)


def make_scenes(n: int, seed: int, shifted: bool = False) -> np.ndarray:
    """(n, K, 3) obstacles [x, y, r]. Shifted cells are denser around the straight line."""
    rng = np.random.default_rng(seed)
    if not shifted:
        xy = rng.uniform(0.15, 0.85, (n, K, 2))
        r = rng.uniform(0.04, 0.11, (n, K))
    else:
        t = rng.uniform(0.2, 0.8, (n, K))
        normal = rng.normal(0, 0.11, (n, K))
        xy = np.stack([t + normal * 0.7071, t - normal * 0.7071], -1).clip(0.1, 0.9)
        r = rng.uniform(0.07, 0.15, (n, K))
    sc = np.concatenate([xy, r[..., None]], -1)
    order = np.argsort(sc[..., 0] + sc[..., 1], axis=1)
    return np.take_along_axis(sc, order[..., None], axis=1)


def seg_clearance(p0: np.ndarray, p1: np.ndarray, scenes: np.ndarray) -> np.ndarray:
    """Smallest gap between segment p0-p1 and any obstacle edge. Shapes: p0,p1 (..., 2), scenes (..., K, 3) broadcast on leading dims."""
    d = p1 - p0
    c = scenes[..., :2]
    p0e, de = p0[..., None, :], d[..., None, :]
    denom = np.maximum((de * de).sum(-1), 1e-12)
    t = np.clip(((c - p0e) * de).sum(-1) / denom, 0, 1)
    closest = p0e + t[..., None] * de
    dist = np.linalg.norm(c - closest, axis=-1) - scenes[..., 2]
    return dist.min(-1)


def plan_clearance(via: np.ndarray, scenes: np.ndarray) -> np.ndarray:
    s = np.broadcast_to(START, via.shape)
    g = np.broadcast_to(GOAL, via.shape)
    return np.minimum(seg_clearance(s, via, scenes), seg_clearance(via, g, scenes))


def plan_length(via: np.ndarray) -> np.ndarray:
    return np.linalg.norm(via - START, axis=-1) + np.linalg.norm(GOAL - via, axis=-1)


def classical_plan(scenes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Exhaustive search over a 21x21 via-point grid. Returns (via, found); N_CANDIDATES collision checks per scene."""
    n = len(scenes)
    via = np.zeros((n, 2))
    found = np.zeros(n, bool)
    for i in range(0, n, 200):
        sc = scenes[i : i + 200]
        cand = np.broadcast_to(GRID, (len(sc), N_CANDIDATES, 2))
        clr = plan_clearance(cand, sc[:, None])
        length = np.where(clr >= MARGIN, plan_length(cand), np.inf)
        best = length.argmin(1)
        ok = np.isfinite(length[np.arange(len(sc)), best])
        via[i : i + 200] = GRID[best]
        found[i : i + 200] = ok
    return via, found


OFFSETS = np.stack(np.meshgrid(np.linspace(-0.1, 0.1, 5), np.linspace(-0.1, 0.1, 5)), -1).reshape(-1, 2)
REFINE_CHECKS = len(OFFSETS)


def refine(scenes: np.ndarray, via: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Local search around a proposed via-point: REFINE_CHECKS collision checks. Returns the shortest feasible neighbour, or the proposal when none is feasible."""
    cand = (via[:, None, :] + OFFSETS).clip(0, 1)
    clr = plan_clearance(cand, scenes[:, None])
    length = np.where(clr >= MARGIN, plan_length(cand), np.inf)
    best = length.argmin(1)
    idx = np.arange(len(via))
    ok = np.isfinite(length[idx, best])
    return np.where(ok[:, None], cand[idx, best], via), ok


def make_solvable(n: int, seed: int, shifted: bool = False) -> tuple[np.ndarray, np.ndarray]:
    scenes = make_scenes(int(n * 1.5) + 50, seed, shifted)
    via, found = classical_plan(scenes)
    return scenes[found][:n], via[found][:n]
