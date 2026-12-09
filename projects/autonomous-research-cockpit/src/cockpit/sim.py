"""The research problem: predict a noisy target from three inputs. The true process is known to the harness, never to the agents,
so a claim can be checked against fresh data drawn from the same process."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

BLOCKS = ("lin", "sq", "cube", "sin", "x1x2", "x1x3", "x2x3")
BLOCK_TEXT = {
    "lin": "linear terms", "sq": "squared terms", "cube": "cubed terms", "sin": "sin(1.5x) terms",
    "x1x2": "x1*x2 interaction", "x1x3": "x1*x3 interaction", "x2x3": "x2*x3 interaction",
}
ALPHAS = (0.01, 0.1, 1.0, 10.0)
N_TRAIN, N_VAL = 50, 40
BASELINE_BLOCKS: tuple[str, ...] = ("lin", "x2x3")
BASELINE_ALPHA = 1.0
REVIEW_SEED0 = 100_000


@dataclass(frozen=True)
class Config:
    blocks: tuple[str, ...]
    alpha: float

    def text(self) -> str:
        names = " + ".join(BLOCK_TEXT[b] for b in self.blocks)
        return f"{names}, ridge alpha {self.alpha:g}"


def normalise(blocks: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    return tuple(b for b in BLOCKS if b in set(blocks))


def sample(n: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    x = rng.uniform(-2, 2, (n, 3))
    y = 0.75 * np.sin(1.5 * x[:, 0]) + 0.8 * x[:, 1] * x[:, 2] + 0.3 * x[:, 0] + rng.normal(0, 0.6, n)
    return x, y


def design(x: np.ndarray, blocks: tuple[str, ...]) -> np.ndarray:
    cols: list[np.ndarray] = []
    for b in blocks:
        if b == "lin":
            cols += [x[:, i] for i in range(3)]
        elif b == "sq":
            cols += [x[:, i] ** 2 for i in range(3)]
        elif b == "cube":
            cols += [x[:, i] ** 3 for i in range(3)]
        elif b == "sin":
            cols += [np.sin(1.5 * x[:, i]) for i in range(3)]
        else:
            i, j = int(b[1]) - 1, int(b[3]) - 1
            cols.append(x[:, i] * x[:, j])
    return np.column_stack(cols)


def val_r2(cfg: Config, seed: int) -> float:
    rng = np.random.default_rng(seed)
    xt, yt = sample(N_TRAIN, rng)
    xv, yv = sample(N_VAL, rng)
    a, b = design(xt, cfg.blocks), design(xv, cfg.blocks)
    mu, sd = a.mean(0), a.std(0) + 1e-9
    a, b = (a - mu) / sd, (b - mu) / sd
    ym = yt.mean()
    w = np.linalg.solve(a.T @ a + cfg.alpha * np.eye(a.shape[1]), a.T @ (yt - ym))
    resid = yv - (b @ w + ym)
    return float(1 - (resid @ resid) / ((yv - yv.mean()) @ (yv - yv.mean())))


BASELINE = Config(BASELINE_BLOCKS, BASELINE_ALPHA)


def paired(cfg: Config, seeds: list[int]) -> dict:
    base = [val_r2(BASELINE, s) for s in seeds]
    cand = [val_r2(cfg, s) for s in seeds]
    deltas = [c - b for c, b in zip(cand, base, strict=True)]
    n = len(deltas)
    mean = math.fsum(deltas) / n
    se = math.sqrt(math.fsum((d - mean) ** 2 for d in deltas) / (n - 1) / n) if n > 1 else None
    return {"seeds": seeds, "baseline": [round(v, 4) for v in base], "candidate": [round(v, 4) for v in cand],
            "mean_candidate": round(math.fsum(cand) / n, 4), "mean_baseline": round(math.fsum(base) / n, 4),
            "delta": round(mean, 4), "se": None if se is None else round(se, 4)}
