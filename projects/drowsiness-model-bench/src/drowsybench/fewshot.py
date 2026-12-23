"""Few-shot personalisation: a handful of labelled windows move the score towards one person's own signs."""

import numpy as np

from .signal import FEATURES

SIGNS = [FEATURES.index(n) for n in ("eyes-closed share", "mean blink seconds", "peak eye speed",
                                     "pupil swing", "pupil slow wave", "blinks per second")]


def personalise(prob: np.ndarray, feats: np.ndarray, support: list[int], labels: np.ndarray,
                scale: np.ndarray, weight: float) -> np.ndarray:
    """Nearest-prototype adjustment on the person's own eye measures, blended with the general model."""
    x = feats[:, SIGNS] / scale[SIGNS]
    s_x, s_y = x[support], labels[support]
    alert, drowsy = s_x[s_y == 0].mean(axis=0), s_x[s_y == 1].mean(axis=0)
    pull = ((x - alert) ** 2).sum(axis=1) - ((x - drowsy) ** 2).sum(axis=1)
    p = np.clip(prob, 1e-4, 1 - 1e-4)
    return 1 / (1 + np.exp(-(np.log(p / (1 - p)) + weight * pull)))


def pick_support(labels: np.ndarray, shots: int, seed: int) -> list[int]:
    r = np.random.default_rng(seed)
    out = []
    for c in (0, 1):
        idx = np.flatnonzero(labels == c)
        if len(idx) <= shots:
            raise ValueError("not enough labelled windows of each state")
        out += r.choice(idx, shots, replace=False).tolist()
    return sorted(out)
