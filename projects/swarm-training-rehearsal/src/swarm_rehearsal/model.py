"""A small real model: a two-layer network on an invented three-class spiral, trained with Adam."""

import numpy as np

SHARDS = 64


def dataset(seed: int, per_class: int = 1500) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    xs, ys = [], []
    for c in range(3):
        r = rng.uniform(0.05, 1, per_class)
        a = c * 2 * np.pi / 3 + r * 4 + rng.normal(0, 0.18, per_class)
        xs.append(np.c_[r * np.cos(a), r * np.sin(a)])
        ys.append(np.full(per_class, c))
    order = rng.permutation(3 * per_class)
    return np.concatenate(xs)[order], np.concatenate(ys)[order]


def init(seed: int) -> list[np.ndarray]:
    rng = np.random.default_rng(seed)
    return [rng.normal(0, 0.8, (2, 48)), np.zeros(48), rng.normal(0, 0.15, (48, 3)), np.zeros(3)]


def forward(p, x):
    h = np.tanh(x @ p[0] + p[1])
    z = h @ p[2] + p[3]
    z = z - z.max(1, keepdims=True)
    return h, np.exp(z) / np.exp(z).sum(1, keepdims=True)


def gradient(p, x, y) -> list[np.ndarray]:
    h, probs = forward(p, x)
    d = probs.copy()
    d[np.arange(len(y)), y] -= 1
    d /= len(y)
    back = (d @ p[2].T) * (1 - h**2)
    return [x.T @ back, back.sum(0), h.T @ d, d.sum(0)]


def evaluate(p, x, y) -> tuple[float, float]:
    _, probs = forward(p, x)
    loss = -np.log(probs[np.arange(len(y)), y] + 1e-12).mean()
    return float(loss), float((probs.argmax(1) == y).mean())


class Adam:
    def __init__(self, params, lr: float = 0.15) -> None:
        self.lr, self.t = lr, 0
        self.m = [np.zeros_like(a) for a in params]
        self.v = [np.zeros_like(a) for a in params]

    def step(self, params, grads) -> None:
        self.t += 1
        for a, g, m, v in zip(params, grads, self.m, self.v):
            m *= 0.9
            m += 0.1 * g
            v *= 0.999
            v += 0.001 * g * g
            a -= self.lr * (m / (1 - 0.9**self.t)) / (np.sqrt(v / (1 - 0.999**self.t)) + 1e-8)

    def state(self) -> list[np.ndarray]:
        return [*self.m, *self.v, np.array(self.t)]

    def load(self, saved: list[np.ndarray]) -> None:
        n = len(self.m)
        self.m, self.v, self.t = saved[:n], saved[n : 2 * n], int(saved[2 * n])
