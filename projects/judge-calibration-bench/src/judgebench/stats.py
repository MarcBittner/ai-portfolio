"""Agreement, per-class precision and recall, and intervals."""

import math
import random


def confusion(truth: list[bool], pred: list[bool]) -> dict:
    pairs = list(zip(truth, pred, strict=True))
    return {
        "tp": sum(t and p for t, p in pairs), "fp": sum(p and not t for t, p in pairs),
        "fn": sum(t and not p for t, p in pairs), "tn": sum(not t and not p for t, p in pairs),
    }


def kappa(truth: list[bool], pred: list[bool]) -> float:
    n = len(truth)
    if not n:
        return 0.0
    po = sum(t == p for t, p in zip(truth, pred, strict=True)) / n
    a, b = sum(truth) / n, sum(pred) / n
    pe = a * b + (1 - a) * (1 - b)
    return 0.0 if pe == 1 else (po - pe) / (1 - pe)


def kappa_ci(truth: list[bool], pred: list[bool], n_boot: int = 1000, seed: int = 1) -> tuple[float, float]:
    rng = random.Random(seed)
    idx = range(len(truth))
    samples = []
    for _ in range(n_boot):
        s = [rng.choice(idx) for _ in idx]
        samples.append(kappa([truth[i] for i in s], [pred[i] for i in s]))
    samples.sort()
    return samples[int(0.025 * n_boot)], samples[int(0.975 * n_boot) - 1]


def ratio(a: int, b: int) -> float | None:
    return a / b if b else None


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if not n:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    mid = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (mid - half) / d), min(1.0, (mid + half) / d)
