"""Turns a window from any camera rate into model inputs."""

import numpy as np

from .synth import WINDOW_SECONDS

MODEL_HZ = 60
STEPS = MODEL_HZ * WINDOW_SECONDS
CHANNELS = ("eye speed", "gaze x", "pupil change", "eyelid openness", "signal present")
FEATURES = ("eyes-closed share", "blinks per second", "mean blink seconds", "peak eye speed",
            "fast movements per second", "pupil swing", "pupil slow wave", "gaze spread", "signal lost share")


def resample(raw: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Linear interpolation onto the model rate, filling gaps. Returns (STEPS, 4) and a presence mask."""
    src = np.linspace(0, 1, len(raw), endpoint=False)
    dst = np.linspace(0, 1, STEPS, endpoint=False)
    out = np.zeros((STEPS, 4))
    for c in range(4):
        ok = ~np.isnan(raw[:, c])
        out[:, c] = np.interp(dst, src[ok], raw[ok, c]) if ok.any() else 0.0
    present = np.interp(dst, src, (~np.isnan(raw[:, 0])).astype(float))
    return out, present


def _speed(x: np.ndarray) -> np.ndarray:
    v = np.linalg.norm(np.diff(x[:, :2], axis=0, prepend=x[:1, :2]), axis=1) * MODEL_HZ
    return np.minimum(v, 800)


def sequence(raw: np.ndarray) -> np.ndarray:
    x, present = resample(raw)
    seq = np.stack([
        np.log1p(_speed(x)) / 5,
        (x[:, 0] - x[:, 0].mean()) / 10,
        x[:, 2] - x[:, 2].mean(),
        x[:, 3],
        present,
    ])
    return seq.astype(np.float32)


def features(raw: np.ndarray) -> np.ndarray:
    x, present = resample(raw)
    closed = x[:, 3] < 0.4
    edges = np.diff(np.concatenate([[0], closed.astype(int), [0]]))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    v = _speed(x)
    fast = np.diff((v > 40).astype(int)) == 1
    pupil = x[:, 2]
    slow = np.convolve(pupil, np.ones(30) / 30, mode="valid")
    return np.array([
        closed.mean(),
        len(starts) / WINDOW_SECONDS,
        float(np.mean(ends - starts)) / MODEL_HZ if len(starts) else 0.0,
        np.percentile(v, 98) / 100,
        fast.sum() / WINDOW_SECONDS,
        pupil.std(),
        slow.std(),
        x[:, 0].std() / 10,
        1 - present.mean(),
    ], dtype=np.float32)
