"""A Gaussian process that picks the next runs by expected improvement, steered by claims for a while."""

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import ndtr

LENGTHS = (0.2, 0.35, 0.6, 1.0, 1.7)
NOISES = (0.03, 0.12, 0.4)
OPEN_SLOTS = 0.25


def _kernel(a: np.ndarray, b: np.ndarray, length: float) -> np.ndarray:
    d = np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(-1)) * np.sqrt(5) / length
    return (1 + d + d * d / 3) * np.exp(-d)


class Surrogate:
    def __init__(self, x: np.ndarray, y: np.ndarray):
        self.mean, self.scale = float(y.mean()), float(y.std()) or 1.0
        self.x, self.y = x, (y - self.mean) / self.scale
        best = -np.inf
        for length in LENGTHS:
            k = _kernel(x, x, length)
            for noise in NOISES:
                f = cho_factor(k + noise * np.eye(len(x)), lower=True)
                fit = -0.5 * self.y @ cho_solve(f, self.y) - np.log(np.diag(f[0])).sum()
                if fit > best + 1e-9:
                    best, self.length, self.noise = fit, length, noise

    def believe(self, at: np.ndarray, value: float) -> None:
        """Take a guess as if it was measured, so that the next pick of the batch goes elsewhere."""
        self.x = np.vstack([self.x, at])
        self.y = np.append(self.y, (value - self.mean) / self.scale)

    def predict(self, at: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        f = cho_factor(_kernel(self.x, self.x, self.length) + self.noise * np.eye(len(self.x)), lower=True)
        k = _kernel(at, self.x, self.length)
        var = 1 - np.einsum("ij,ji->i", k, cho_solve(f, k.T))
        return k @ cho_solve(f, self.y) * self.scale + self.mean, np.sqrt(np.clip(var, 1e-9, None)) * self.scale


def expected_improvement(mean: np.ndarray, sd: np.ndarray, best: float) -> np.ndarray:
    z = (mean - best) / sd
    return (mean - best) * ndtr(z) + sd * np.exp(-0.5 * z * z) / np.sqrt(2 * np.pi)


def open_slots(size: int) -> int:
    """How many runs of a batch ignore the claims."""
    return max(1, round(size * OPEN_SLOTS))


def pick(x: np.ndarray, y: np.ndarray, kept: np.ndarray | None, limit: float | None, candidates: np.ndarray,
         size: int, weight: np.ndarray | None = None) -> list[dict]:
    """The next batch as rows of candidates. weight below 1 marks candidates outside the claims."""
    size = min(size, len(candidates))
    if len(y) < 2:
        return [{"at": i, "mean": None, "sd": None, "allowed": None, "open": True} for i in range(size)]
    model = Surrogate(x, y)
    limits = Surrogate(x, kept) if limit is not None and kept is not None else None
    fine = np.ones(len(y), bool) if limits is None else kept >= limit
    best = float(y[fine].max()) if fine.any() else None
    free = size if weight is None else open_slots(size)
    left, out = np.ones(len(candidates), bool), []
    for n in range(size):
        mean, sd = model.predict(candidates)
        gain = expected_improvement(mean, sd, best) if best is not None else np.ones(len(candidates))
        allowed = np.ones(len(candidates))
        if limits is not None:
            m, s = limits.predict(candidates)
            allowed = ndtr((m - limit) / s)
        is_open = n >= size - free
        value = gain * allowed * (1 if weight is None or is_open else weight)
        # Far below the best all gains round to zero. The tiny mean keeps the order.
        value = np.where(left, value + 1e-12 * (mean - mean.min()), -1)
        i = int(np.argmax(value))
        left[i] = False
        out.append({"at": i, "mean": float(mean[i]), "sd": float(sd[i]), "allowed": float(allowed[i]), "open": is_open})
        model.believe(candidates[i], float(mean[i]))
        if limits is not None:
            limits.believe(candidates[i], float(m[i]))
    return out
