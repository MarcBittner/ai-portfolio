"""A four-weight ranking head standing in for the large model: real gradient descent, invented data."""

import math
import random

ENGINES = {
    "pocket": "Cryptic pockets",
    "small": "Small molecules",
    "nucleic": "Nucleic acids",
    "degrader": "Degraders",
}
FEATURES = ["engine_score", "replica_agreement", "input_quality", "novelty"]
BASE = [4.0, 0.0, 0.0, 0.0]
# What this site's scientists actually care about, per engine. The app never shows these to the trainer.
_TASTE = {
    "pocket": [1.0, 3.0, 0.6, 0.0],
    "small": [1.6, 1.6, 1.2, 0.0],
    "nucleic": [1.6, 0.0, 3.0, 0.0],
    "degrader": [1.4, 1.2, 1.4, 0.0],
}


def candidates(engine: str, n: int, seed: int, prefix: str) -> list[dict]:
    rng = random.Random(seed)
    return [
        {
            "id": f"{prefix}-{i + 1:02d}",
            "engine": engine,
            "features": [round(rng.random(), 2) for _ in FEATURES],
        }
        for i in range(n)
    ]


def scientist_call(row: dict) -> bool:
    taste = _TASTE[row["engine"]]
    return sum(w * (x - 0.5) for w, x in zip(taste, row["features"], strict=True)) > 0


def score(weights: list[float], features: list[float]) -> float:
    z = sum(w * (x - 0.5) for w, x in zip(weights, features, strict=True))
    return 1 / (1 + math.exp(-z))


def post_train(start: list[float], labelled: list[dict], steps: int = 300, rate: float = 1.0) -> list[float]:
    w = list(start)
    for _ in range(steps):
        grad = [0.0] * len(w)
        for row in labelled:
            err = score(w, row["features"]) - (1.0 if row["accepted"] else 0.0)
            for j, x in enumerate(row["features"]):
                grad[j] += err * (x - 0.5)
        w = [wj - rate * (g / len(labelled) + 0.01 * (wj - sj)) for wj, g, sj in zip(w, grad, start, strict=True)]
    return [round(x, 3) for x in w]


def agreement(weights: list[float], rows: list[dict]) -> float:
    hits = sum((score(weights, r["features"]) > 0.5) == r["accepted"] for r in rows)
    return round(100 * hits / len(rows), 1)


def labelled_set(per_engine: int, seed: int, prefix: str) -> list[dict]:
    rows = []
    for k, engine in enumerate(ENGINES):
        for row in candidates(engine, per_engine, seed + k, f"{prefix}-{engine}"):
            rows.append({**row, "accepted": scientist_call(row)})
    return rows
