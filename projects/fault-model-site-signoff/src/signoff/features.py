"""The same four features per sensor, written twice on purpose.

`notebook` is how a data scientist writes it: the whole trace at once. `product` is how the software on the tool
does it: one sample at a time, in single precision, without keeping the trace. They share no code.
"""
import numpy as np

from .plant import SAMPLES, SENSORS

THIRD = 7
FEATURES = ("mean", "spread", "drift", "peak")


def notebook(traces: np.ndarray) -> np.ndarray:
    """[run, sensor, sample] to [run, sensor, feature]."""
    mean = np.nanmean(traces, axis=2)
    spread = np.nanstd(traces, axis=2)
    drift = np.nanmean(traces[:, :, -THIRD:], axis=2) - np.nanmean(traces[:, :, :THIRD], axis=2)
    peak = np.nanmax(np.abs(traces - mean[:, :, None]), axis=2)
    return np.stack([mean, spread, drift, peak], axis=2)


def product(traces: np.ndarray, build: str) -> np.ndarray:
    """rc1 counts a missing sample as zero, rc2 repeats the last value, rc3 skips it."""
    shape = traces.shape[:2]
    count, mean, square = (np.zeros(shape, np.float32) for _ in range(3))
    head, head_n, tail, tail_n = (np.zeros(shape, np.float32) for _ in range(4))
    low, high = np.full(shape, np.inf, np.float32), np.full(shape, -np.inf, np.float32)
    last = np.broadcast_to(np.array([s[3] for s in SENSORS], np.float32), shape).copy()
    for t in range(SAMPLES):
        x = traces[:, :, t].astype(np.float32)
        missing = np.isnan(x)
        if build == "rc1":
            x, use = np.where(missing, np.float32(0), x), np.ones(shape, bool)
        elif build == "rc2":
            x, use = np.where(missing, last, x), np.ones(shape, bool)
        else:
            x, use = np.where(missing, np.float32(0), x), ~missing
        last = np.where(use, x, last)
        count = count + use
        step = np.where(use, x - mean, 0)
        mean = mean + step / np.maximum(count, 1)
        square = square + step * np.where(use, x - mean, 0)
        low, high = np.where(use, np.minimum(low, x), low), np.where(use, np.maximum(high, x), high)
        if t < THIRD:
            head, head_n = head + np.where(use, x, 0), head_n + use
        if t >= SAMPLES - THIRD:
            tail, tail_n = tail + np.where(use, x, 0), tail_n + use
    spread = np.sqrt(square / count)
    return np.stack([mean, spread, tail / tail_n - head / head_n, np.maximum(high - mean, mean - low)], axis=2)
