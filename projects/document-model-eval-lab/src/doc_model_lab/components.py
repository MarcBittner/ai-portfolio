"""Reusable modeling components. Every model exposes the same four calls, so the evaluation harness, the registry
and a team's own service can swap one for another: fit, adapt, predict_proba, n_params."""

from __future__ import annotations

import time
import zlib
from typing import Protocol

import numpy as np

DIM = 2048
_cache: dict[str, int] = {}


def _h(tok: str) -> int:
    v = _cache.get(tok)
    if v is None:
        v = _cache[tok] = zlib.crc32(tok.encode()) % DIM
    return v


def featurize(texts: list[str]) -> np.ndarray:
    """Hashed unigram + bigram term frequencies, L2-normalised."""
    X = np.zeros((len(texts), DIM), dtype=np.float32)
    for i, t in enumerate(texts):
        w = t.split()
        for a, b in zip(w, w[1:], strict=False):
            X[i, _h(a + "_" + b)] += 0.5
        for a in w:
            X[i, _h(a)] += 1.0
    n = np.linalg.norm(X, axis=1, keepdims=True)
    return X / np.maximum(n, 1e-6)


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


class Model(Protocol):
    name: str

    def fit(self, X: np.ndarray, y: np.ndarray, epochs: int = 30, lr: float = 0.01, seed: int = 0) -> Model: ...
    def adapt(
        self,
        X: np.ndarray,
        y: np.ndarray,
        epochs: int = 20,
        lr: float = 0.003,
        freeze_encoder: bool = False,
        seed: int = 0,
    ) -> Model: ...
    def predict_proba(self, X: np.ndarray) -> np.ndarray: ...
    def n_params(self) -> int: ...


class _Adam:
    def __init__(self, params: list[np.ndarray], lr: float):
        self.p, self.lr, self.t = params, lr, 0
        self.m = [np.zeros_like(p) for p in params]
        self.v = [np.zeros_like(p) for p in params]

    def step(self, grads: list[np.ndarray | None]) -> None:
        self.t += 1
        for i, g in enumerate(grads):
            if g is None:
                continue
            self.m[i] = 0.9 * self.m[i] + 0.1 * g
            self.v[i] = 0.999 * self.v[i] + 0.001 * g * g
            mh = self.m[i] / (1 - 0.9**self.t)
            vh = self.v[i] / (1 - 0.999**self.t)
            self.p[i] -= self.lr * mh / (np.sqrt(vh) + 1e-8)


class Net:
    """hidden=0 is multinomial logistic regression; hidden>0 is a one-hidden-layer ReLU network."""

    def __init__(self, name: str, n_classes: int, hidden: int = 0, seed: int = 0):
        self.name, self.hidden, self.k = name, hidden, n_classes
        r = np.random.default_rng(seed)
        if hidden:
            self.W1 = (r.standard_normal((DIM, hidden)) * np.sqrt(2 / DIM)).astype(np.float32)
            self.b1 = np.zeros(hidden, dtype=np.float32)
            self.W2 = (r.standard_normal((hidden, n_classes)) * np.sqrt(1 / hidden)).astype(np.float32)
        else:
            self.W2 = np.zeros((DIM, n_classes), dtype=np.float32)
        self.b2 = np.zeros(n_classes, dtype=np.float32)

    def _forward(self, X):
        if self.hidden:
            h = np.maximum(X @ self.W1 + self.b1, 0)
            return h, h @ self.W2 + self.b2
        return X, X @ self.W2 + self.b2

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        return softmax(self._forward(X)[1])

    def n_params(self) -> int:
        return sum(p.size for p in self._params())

    def _params(self):
        return [self.W1, self.b1, self.W2, self.b2] if self.hidden else [self.W2, self.b2]

    def _train(self, X, y, epochs, lr, seed, freeze):
        r = np.random.default_rng(seed)
        opt = _Adam(self._params(), lr)
        Y = np.eye(self.k, dtype=np.float32)[y]
        for _ in range(epochs):
            idx = r.permutation(len(X))
            for s in range(0, len(X), 32):
                b = idx[s : s + 32]
                a, logits = self._forward(X[b])
                d = (softmax(logits) - Y[b]) / len(b)
                gW2, gb2 = a.T @ d, d.sum(0)
                if self.hidden:
                    dh = (d @ self.W2.T) * (a > 0)
                    opt.step([None if freeze else X[b].T @ dh, None if freeze else dh.sum(0), gW2, gb2])
                else:
                    opt.step([gW2, gb2])
        return self

    def fit(self, X, y, epochs=30, lr=0.01, seed=0):
        return self._train(X, np.asarray(y), epochs, lr, seed, False)

    def adapt(self, X, y, epochs=20, lr=0.003, freeze_encoder=False, seed=0):
        return self._train(X, np.asarray(y), epochs, lr, seed, freeze_encoder and bool(self.hidden))

    def clone(self, name: str) -> Net:
        c = Net(name, self.k, self.hidden)
        for dst, src in zip(c._params(), self._params(), strict=True):
            dst[...] = src
        return c


class KeywordRules:
    """The no-training baseline every learned model has to beat: count each class's shared cue words."""

    name = "keyword rules"

    def __init__(self, cues: list[list[str]]):
        self.cues = [set(c) for c in cues]

    def predict_proba(self, X_text: list[str]) -> np.ndarray:
        s = np.array([[sum(w in c for w in t.split()) for c in self.cues] for t in X_text], dtype=np.float32) + 0.1
        return s / s.sum(axis=1, keepdims=True)

    def n_params(self) -> int:
        return sum(len(c) for c in self.cues)


def timed_proba(fn, X, repeats: int = 3) -> tuple[np.ndarray, float]:
    best = 1e9
    out = None
    for _ in range(repeats):
        t = time.perf_counter()
        out = fn(X)
        best = min(best, time.perf_counter() - t)
    return out, best / len(X) * 1000
