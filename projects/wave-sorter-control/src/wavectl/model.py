"""Finish-time model: least squares on simulated shifts, scored on shifts it did not train on."""

import random
from functools import lru_cache

from .floor import CARRIERS, Floor


class Model:
    def __init__(self, weights):
        self.weights = weights

    def predict(self, features):
        return sum(w * x for w, x in zip(self.weights, (1.0, *features), strict=True))


def solve(matrix, vector):
    n = len(vector)
    rows = [matrix[i] + [vector[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(rows[r][col]))
        rows[col], rows[pivot] = rows[pivot], rows[col]
        for r in range(n):
            if r != col:
                factor = rows[r][col] / rows[col][col]
                rows[r] = [a - factor * b for a, b in zip(rows[r], rows[col], strict=True)]
    return [rows[i][n] / rows[i][i] for i in range(n)]


def fit(samples):
    xs = [(1.0, *f) for f, _ in samples]
    ys = [y for _, y in samples]
    n = len(xs[0])
    xtx = [[sum(x[i] * x[j] for x in xs) for j in range(n)] for i in range(n)]
    xty = [sum(x[i] * y for x, y in zip(xs, ys, strict=True)) for i in range(n)]
    return Model(solve(xtx, xty))


def shift_samples(seed):
    """Play one shift with random jams and lane changes; label each snapshot with what really happened."""
    rng = random.Random(seed)
    floor = Floor(seed=seed)
    if rng.random() < 0.5:
        floor.set_flex(rng.choice(CARRIERS))
    seen = []
    while not floor.done() and floor.now < 600:
        if floor.now % 30 == 5 and rng.random() < 0.5:
            floor.jam(rng.choice(("D1", "D2", "D3")), rng.randint(5, 20))
        if floor.now % 5 == 0:
            naive_rate = sum(9 if c == "Ground" else 6 if c == "Air" else 5 for c in CARRIERS)
            left = 0
            naive = {}
            for wave in floor.release_order():
                left += sum(wave["remaining"].values())
                naive[wave["id"]] = left / naive_rate
            seen += [(floor.now, wave_id, f, naive[wave_id]) for wave_id, f in floor.features().items()]
        floor.tick()
    finished = {w["id"]: w["finished"] for w in floor.waves}
    return [(f, finished[w] - now, naive) for now, w, f, naive in seen if finished[w] is not None]


@lru_cache(maxsize=1)
def trained():
    train = [s for seed in range(100, 140) for s in shift_samples(seed)]
    held = [s for seed in range(900, 912) for s in shift_samples(seed)]
    model = fit([(f, y) for f, y, _ in train])
    score = {
        "train_shifts": 40, "test_shifts": 12, "test_predictions": len(held),
        "model_error_min": round(sum(abs(model.predict(f) - y) for f, y, _ in held) / len(held), 1),
        "rate_math_error_min": round(sum(abs(naive - y) for _, y, naive in held) / len(held), 1),
    }
    return model, score
