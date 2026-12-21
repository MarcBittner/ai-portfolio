"""Tiny shared-trunk network (numpy): a policy head (cruise / slow / brake) and a world head (gap in 2 s)."""
from __future__ import annotations

import numpy as np

from .data import Scenes


class Net:
    def __init__(self, n_in: int, hidden: int = 8, seed: int = 0):
        r = np.random.default_rng(seed)
        self.p = {
            "w1": r.normal(0, 0.5, (n_in, hidden)), "b1": np.zeros(hidden),
            "wa": r.normal(0, 0.5, (hidden, 3)), "ba": np.zeros(3),
            "ww": r.normal(0, 0.5, (hidden, 1)), "bw": np.zeros(1),
        }

    def forward(self, x):
        h = np.tanh(x @ self.p["w1"] + self.p["b1"])
        z = h @ self.p["wa"] + self.p["ba"]
        z = np.exp(z - z.max(1, keepdims=True))
        return h, z / z.sum(1, keepdims=True), (h @ self.p["ww"] + self.p["bw"])[:, 0]

    def predict(self, x):
        _, prob, gap = self.forward(x)
        return prob.argmax(1), gap


def fit(data: Scenes, weights: np.ndarray, steps: int = 300, lr: float = 0.02, seed: int = 0) -> Net:
    net = Net(data.x.shape[1], seed=seed)
    w = weights / weights.sum()
    m = {k: np.zeros_like(v) for k, v in net.p.items()}
    v = {k: np.zeros_like(x) for k, x in net.p.items()}
    onehot = np.eye(3)[data.action]
    for t in range(1, steps + 1):
        h, prob, gap = net.forward(data.x)
        da = (prob - onehot) * w[:, None]
        dw = (gap - data.gap_2s) * w * 10.0
        dh = da @ net.p["wa"].T + dw[:, None] @ net.p["ww"].T
        dz = dh * (1 - h**2)
        g = {
            "wa": h.T @ da, "ba": da.sum(0), "ww": h.T @ dw[:, None], "bw": dw.sum(keepdims=True),
            "w1": data.x.T @ dz, "b1": dz.sum(0),
        }
        for k in net.p:
            m[k] = 0.9 * m[k] + 0.1 * g[k]
            v[k] = 0.999 * v[k] + 0.001 * g[k] ** 2
            net.p[k] -= lr * (m[k] / (1 - 0.9**t)) / (np.sqrt(v[k] / (1 - 0.999**t)) + 1e-8)
    return net


def balanced_weights(slice_id: np.ndarray, power: float = 0.5) -> np.ndarray:
    counts = np.bincount(slice_id).astype(float)
    return (1.0 / counts[slice_id]) ** power
