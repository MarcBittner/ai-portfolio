"""Made-up inspection results. No neural network runs: scores and timings are drawn from a seeded generator."""

from __future__ import annotations

import random
from functools import lru_cache

CONDITIONS = {"normal light": 0.55, "glare": 0.15, "motion blur": 0.15, "new bottle shape": 0.15}
DEFECTS = ("scratch", "missing cap", "crooked label")
PARTS = 3000
SEED = 7

MODELS = {"v1": "v1, on the line now", "v2": "v2, candidate", "v3": "v3, candidate retrained with glare frames"}
PRECISIONS = ("fp32", "fp16", "int8")
LATENCY_MS = {"v1": 17.0, "v2": 21.0, "v3": 21.0}
SPEED = {"fp32": 1.65, "fp16": 1.0, "int8": 0.6}

# mean score on a defective part, mean score on a good part
_BASE = {"v1": (0.70, 0.27), "v2": (0.83, 0.16), "v3": (0.83, 0.16)}
_CONDITION = {
    "normal light": (0.0, 0.0),
    "glare": (-0.06, 0.05),
    "motion blur": (-0.07, 0.02),
    "new bottle shape": (-0.05, 0.04),
}


def _means(model: str, precision: str, condition: str, truth: str) -> tuple[float, float]:
    hit, good = _BASE[model]
    d_hit, d_good = _CONDITION[condition]
    hit, good = hit + d_hit, good + d_good
    if model != "v1" and condition == "new bottle shape":
        hit += 0.04
    if truth == "scratch" and condition == "glare":
        hit += {"v1": 0.0, "v2": -0.27, "v3": 0.03}[model]
    if precision == "int8":
        hit -= 0.17 if truth == "scratch" else 0.03
        good += 0.02
    return hit, good


def _clip(x: float) -> float:
    return round(min(0.99, max(0.01, x)), 3)


@lru_cache(maxsize=1)
def parts() -> tuple[tuple[str, str, str], ...]:
    rng = random.Random(SEED)
    out = []
    for i in range(PARTS):
        condition = rng.choices(list(CONDITIONS), list(CONDITIONS.values()))[0]
        truth = rng.choices(("good", *DEFECTS), (0.79, 0.09, 0.06, 0.06))[0]
        out.append((f"P{i + 1:05d}", condition, truth))
    return tuple(out)


@lru_cache(maxsize=16)
def results(model: str, precision: str) -> tuple[dict, ...]:
    """One row per part. The same part draws the same noise for every model, so differences are the model's."""
    out = []
    for i, (part, condition, truth) in enumerate(parts()):
        rng = random.Random(f"{SEED}:{i}")
        noise, jitter = rng.gauss(0, 0.11), rng.gauss(0, 0.09)
        hit, good = _means(model, precision, condition, truth)
        score = _clip((good if truth == "good" else hit) + noise)
        label = truth if truth != "good" else DEFECTS[i % len(DEFECTS)]
        latency = round(LATENCY_MS[model] * SPEED[precision] * max(0.8, 1 + jitter), 1)
        out.append(
            {"part": part, "condition": condition, "truth": truth, "label": label, "score": score, "latency_ms": latency}
        )
    return tuple(out)
