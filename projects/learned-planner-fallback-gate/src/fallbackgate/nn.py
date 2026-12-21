from __future__ import annotations

import numpy as np


class MLP:
    """One tanh hidden layer, trained full-batch with Adam. loss is 'mse' (linear head) or 'bce' (logit head)."""

    def __init__(self, n_in: int, n_hidden: int, n_out: int, loss: str, seed: int = 0):
        rng = np.random.default_rng(seed)
        self.loss = loss
        self.p = {
            "w1": rng.normal(0, 1 / np.sqrt(n_in), (n_in, n_hidden)),
            "b1": np.zeros(n_hidden),
            "w2": rng.normal(0, 1 / np.sqrt(n_hidden), (n_hidden, n_out)),
            "b2": np.zeros(n_out),
        }
        self.mu = np.zeros(n_in)
        self.sd = np.ones(n_in)

    def forward(self, x: np.ndarray) -> np.ndarray:
        h = np.tanh(((x - self.mu) / self.sd) @ self.p["w1"] + self.p["b1"])
        return h @ self.p["w2"] + self.p["b2"]

    def fit(self, x: np.ndarray, y: np.ndarray, epochs: int = 500, lr: float = 0.01) -> MLP:
        self.mu, self.sd = x.mean(0), x.std(0) + 1e-9
        xs = (x - self.mu) / self.sd
        y = y.reshape(len(x), -1)
        m = {k: np.zeros_like(v) for k, v in self.p.items()}
        v2 = {k: np.zeros_like(v) for k, v in self.p.items()}
        for step in range(1, epochs + 1):
            h = np.tanh(xs @ self.p["w1"] + self.p["b1"])
            out = h @ self.p["w2"] + self.p["b2"]
            d_out = (out - y) / len(x) if self.loss == "mse" else (1 / (1 + np.exp(-out)) - y) / len(x)
            d_h = (d_out @ self.p["w2"].T) * (1 - h**2)
            grads = {"w1": xs.T @ d_h, "b1": d_h.sum(0), "w2": h.T @ d_out, "b2": d_out.sum(0)}
            for k, g in grads.items():
                m[k] = 0.9 * m[k] + 0.1 * g
                v2[k] = 0.999 * v2[k] + 0.001 * g * g
                self.p[k] -= lr * (m[k] / (1 - 0.9**step)) / (np.sqrt(v2[k] / (1 - 0.999**step)) + 1e-8)
        return self


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def fit_temperature(logits: np.ndarray, y: np.ndarray) -> float:
    best, best_nll = 1.0, np.inf
    for t in np.exp(np.linspace(np.log(0.5), np.log(30), 80)):
        p = np.clip(sigmoid(logits / t), 1e-9, 1 - 1e-9)
        nll = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
        if nll < best_nll:
            best, best_nll = float(t), nll
    return best


def auc(score: np.ndarray, y: np.ndarray) -> float:
    pos, neg = score[y == 1], score[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    diff = pos[:, None] - neg[None, :]
    return float(((diff > 0).sum() + 0.5 * (diff == 0).sum()) / diff.size)


def reliability(p: np.ndarray, y: np.ndarray, bins: int = 10) -> tuple[float, list[dict]]:
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    rows, ece = [], 0.0
    for b in range(bins):
        sel = idx == b
        if not sel.any():
            continue
        conf, acc = float(p[sel].mean()), float(y[sel].mean())
        ece += sel.mean() * abs(conf - acc)
        rows.append({"lo": round(edges[b], 2), "hi": round(edges[b + 1], 2), "n": int(sel.sum()), "confidence": round(conf, 3), "observed": round(acc, 3)})
    return float(ece), rows
