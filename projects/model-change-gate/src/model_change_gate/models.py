"""Logistic regression over text n-grams, written in plain Python."""

import math
import random
import re
from functools import lru_cache

from . import data


def words(text: str) -> list[str]:
    w = re.findall(r"\w+", text.lower())
    return w + [f"{a}_{b}" for a, b in zip(w, w[1:], strict=False)]


def chars(text: str) -> list[str]:
    s = f" {' '.join(text.lower().split())} "
    return [s[i : i + n] for n in (3, 4, 5) for i in range(len(s) - n + 1)]


class Model:
    def __init__(self, labels, featurise, rows, label_of, epochs=14, rate=0.5, seed=1):
        self.labels, self.featurise = labels, featurise
        self.w = {label: {} for label in labels}
        self.b = dict.fromkeys(labels, 0.0)
        rows, rng = list(rows), random.Random(seed)
        for epoch in range(epochs):
            rng.shuffle(rows)
            step = rate / (1 + epoch * 0.3)
            for row in rows:
                x = self._vector(row["text"])
                p = self._probs(x)
                for label in labels:
                    g = step * ((label == label_of(row)) - p[label])
                    w = self.w[label]
                    for f, v in x.items():
                        w[f] = w.get(f, 0.0) + g * v
                    self.b[label] += g * 0.1

    def _vector(self, text):
        x = {}
        for f in self.featurise(text):
            x[f] = x.get(f, 0.0) + 1.0
        norm = math.sqrt(sum(v * v for v in x.values())) or 1.0
        return {f: 3.0 * v / norm for f, v in x.items()}

    def _probs(self, x):
        z = {k: self.b[k] + sum(self.w[k].get(f, 0.0) * v for f, v in x.items())
             for k in self.labels}
        top = max(z.values())
        e = {k: math.exp(v - top) for k, v in z.items()}
        total = sum(e.values())
        return {k: v / total for k, v in e.items()}

    def probs(self, text):
        return self._probs(self._vector(text))


@lru_cache(maxsize=1)
def old_models() -> dict[str, Model]:
    return {
        c: Model([c, "benign"], words, data.old_training(c), lambda r: r["category"])
        for c in data.CATEGORIES
    }


@lru_cache(maxsize=32)
def new_model(patches: tuple[str, ...] = ()) -> Model:
    labels = [*data.CATEGORIES, "benign"]
    return Model(labels, chars, data.new_training(patches), lambda r: r["category"],
                 epochs=20, rate=0.8)


def old_scores(text: str) -> dict[str, float]:
    return {c: m.probs(text)[c] for c, m in old_models().items()}


def new_scores(text: str, patches: tuple[str, ...] = ()) -> dict[str, float]:
    p = new_model(patches).probs(text)
    return {c: p[c] for c in data.CATEGORIES}
