"""Cost model fitted on a synthetic lane history by ordinary least squares (pure Python)."""
from __future__ import annotations

import random
from dataclasses import dataclass

FEATURES = ("bias", "miles", "weight_k", "fuel", "peak")
LANES = [
    ("Chicago IL", "Dallas TX", 925, 1.26), ("Atlanta GA", "Columbus OH", 575, 1.12),
    ("Los Angeles CA", "Phoenix AZ", 370, 1.24), ("Minneapolis MN", "Kansas City MO", 440, 1.07),
    ("Savannah GA", "Charlotte NC", 250, 1.10), ("Seattle WA", "Boise ID", 500, 1.06),
]
TRUE_COEF = [180.0, 1.62, 14.0, 95.0, 120.0]


@dataclass(frozen=True)
class Quote:
    qid: int
    origin: str
    dest: str
    miles: int
    weight_k: float
    fuel: float
    peak: int
    cost: float
    market: float

    def x(self) -> list[float]:
        return [1.0, float(self.miles), self.weight_k, self.fuel, float(self.peak)]


def make_quote(rng: random.Random, qid: int) -> Quote:
    o, d, m, premium = rng.choice(LANES)
    miles = int(m * rng.uniform(0.95, 1.05))
    q = Quote(qid, o, d, miles, round(rng.uniform(8, 44), 1), round(rng.uniform(3.4, 4.6), 2),
              int(rng.random() < 0.3), 0.0, 0.0)
    cost = sum(c * v for c, v in zip(TRUE_COEF, q.x(), strict=True)) * rng.gauss(1.0, 0.04)
    market = cost * rng.gauss(premium, 0.05)
    return Quote(qid, o, d, miles, q.weight_k, q.fuel, q.peak, round(cost, 2), round(market, 2))


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        for r in range(i + 1, n):
            f = m[r][i] / m[i][i]
            for c in range(i, n + 1):
                m[r][c] -= f * m[i][c]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - sum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x


class CostModel:
    def __init__(self, history: list[Quote]):
        k = len(FEATURES)
        xtx = [[sum(q.x()[i] * q.x()[j] for q in history) for j in range(k)] for i in range(k)]
        xty = [sum(q.x()[i] * q.cost for q in history) for i in range(k)]
        self.coef = _solve(xtx, xty)
        self.mape = sum(abs(self.predict(q) - q.cost) / q.cost for q in history) / len(history)

    def predict(self, q: Quote) -> float:
        return sum(c * v for c, v in zip(self.coef, q.x(), strict=True))


def fit(seed: int = 7, n: int = 600) -> CostModel:
    rng = random.Random(seed)
    return CostModel([make_quote(rng, -i) for i in range(1, n + 1)])
