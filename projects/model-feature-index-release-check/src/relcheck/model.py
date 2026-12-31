"""Logistic regression, AUC and the population stability index, in plain Python."""

import math


def train(xs: list, ys: list, epochs: int = 60, rate: float = 0.6) -> list:
    n, k = len(xs), len(xs[0])
    w = [0.0] * (k + 1)
    for _ in range(epochs):
        g = [0.0] * (k + 1)
        for x, y in zip(xs, ys, strict=True):
            e = score(w, x) - y
            for i in range(k):
                g[i] += e * x[i]
            g[k] += e
        w = [wi - rate * gi / n for wi, gi in zip(w, g, strict=True)]
    return w


def score(w: list, x: list) -> float:
    z = w[-1] + sum(a * b for a, b in zip(w, x, strict=False))
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def auc(w: list, xs: list, ys: list) -> float:
    ranked = sorted(zip((score(w, x) for x in xs), ys, strict=True))
    pos = sum(ys)
    ranks = sum(i for i, (_, y) in enumerate(ranked, 1) if y)
    return (ranks - pos * (pos + 1) / 2) / (pos * (len(ys) - pos))


def psi(before: list, after: list, bins: int = 10) -> float:
    s = sorted(before)
    edges = [s[len(s) * i // bins] for i in range(1, bins)]

    def shares(values):
        counts = [0] * bins
        for v in values:
            counts[sum(v > e for e in edges)] += 1
        return [max(c / len(values), 1e-4) for c in counts]

    return sum((q - p) * math.log(q / p) for p, q in zip(shares(before), shares(after), strict=True))
