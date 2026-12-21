"""Seeded synthetic freight invoices, the rule engine, and a small logistic model."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass

FEATURES = ["rate_ratio", "weight_gap", "accessorials", "dup_score", "fuel_idx"]


@dataclass
class Invoice:
    id: int
    x: list[float]
    overbilled: bool


def _truth(x: list[float], rng: random.Random) -> bool:
    ratio, wgap, acc, dup, fuel = x
    s = 6.0 * (ratio - 1.0) + 2.5 * wgap + 0.35 * acc + 3.0 * dup - 0.8 * fuel
    return rng.random() < 1 / (1 + math.exp(-(s * 3 - 1.2)))


def make(n: int, seed: int, fuel_shift: float = 0.0) -> list[Invoice]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        fuel = rng.gauss(0.0, 0.3) + fuel_shift
        ratio = rng.gauss(1.0, 0.04) + 0.1 * fuel + (rng.random() < 0.18) * rng.uniform(0.04, 0.2)
        x = [ratio, abs(rng.gauss(0, 0.08)), float(rng.randint(0, 4)),
             (rng.random() < 0.07) * rng.uniform(0.5, 1.0), fuel]
        out.append(Invoice(i, x, _truth(x, rng)))
    return out


def rule_engine(x: list[float]) -> bool:
    ratio, wgap, acc, dup, _ = x
    return ratio > 1.05 or wgap > 0.15 or acc >= 4 or dup > 0.6


def _sig(z: float) -> float:
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


class Model:
    def __init__(self) -> None:
        self.w = [0.0] * len(FEATURES)
        self.b = 0.0
        self.mu = [0.0] * len(FEATURES)
        self.sd = [1.0] * len(FEATURES)

    def fit(self, data: list[Invoice], epochs: int = 40, lr: float = 0.3) -> Model:
        n = len(data)
        for j in range(len(FEATURES)):
            col = [d.x[j] for d in data]
            self.mu[j] = sum(col) / n
            self.sd[j] = (sum((c - self.mu[j]) ** 2 for c in col) / n) ** 0.5 or 1.0
        for _ in range(epochs):
            gw = [0.0] * len(FEATURES)
            gb = 0.0
            for d in data:
                e = self.prob(d.x) - d.overbilled
                z = self._z(d.x)
                for j in range(len(FEATURES)):
                    gw[j] += e * z[j]
                gb += e
            self.w = [w - lr * g / n for w, g in zip(self.w, gw, strict=True)]
            self.b -= lr * gb / n
        return self

    def _z(self, x: list[float]) -> list[float]:
        return [(v - m) / s for v, m, s in zip(x, self.mu, self.sd, strict=True)]

    def prob(self, x: list[float]) -> float:
        return _sig(sum(w * v for w, v in zip(self.w, self._z(x), strict=True)) + self.b)

    def predict(self, x: list[float]) -> bool:
        return self.prob(x) >= 0.5


def psi(base: list[float], cur: list[float], bins: int = 10) -> float:
    lo, hi = min(base), max(base)
    step = (hi - lo) / bins or 1.0

    def dist(v: list[float]) -> list[float]:
        c = [0] * bins
        for a in v:
            c[min(bins - 1, max(0, int((a - lo) / step)))] += 1
        return [max(k / len(v), 1e-4) for k in c]

    return sum((q - p) * math.log(q / p) for p, q in zip(dist(base), dist(cur), strict=True))


def score(pred: list[bool], data: list[Invoice]) -> dict:
    tp = sum(p and d.overbilled for p, d in zip(pred, data, strict=True))
    fp = sum(p and not d.overbilled for p, d in zip(pred, data, strict=True))
    fn = sum((not p) and d.overbilled for p, d in zip(pred, data, strict=True))
    hit = sum(p == d.overbilled for p, d in zip(pred, data, strict=True))
    return {"accuracy": round(hit / len(data), 3),
            "precision": round(tp / (tp + fp), 3) if tp + fp else 0.0,
            "recall": round(tp / (tp + fn), 3) if tp + fn else 0.0}


COST_PER_1K = {"rules": 0.002, "model": 0.011}


def timed(fn, items) -> tuple[list[bool], float]:
    t = time.perf_counter()
    out = [fn(i) for i in items]
    return out, (time.perf_counter() - t) * 1e6 / max(1, len(items))
