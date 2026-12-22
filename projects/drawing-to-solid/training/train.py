"""Train both detector versions on synthetic drawings: python training/train.py"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from drawing_to_solid.detector import HALF, PATCH, WEIGHTS, detect, forward  # noqa: E402
from drawing_to_solid.drawings import random_drawing  # noqa: E402


def dataset(seed: int, drawings: int, scanned_share: float):
    rng = np.random.default_rng(seed)
    xs, labels = [], []
    for _ in range(drawings):
        d = random_drawing(rng, scanned=rng.random() < scanned_share)
        padded = np.pad(d.image, HALF)
        points = []
        for h in d.holes:
            for _ in range(10):
                x, y = h.x + rng.uniform(-1.4, 1.4), h.y + rng.uniform(-1.4, 1.4)
                points.append((x, y, 1.0, h.r / 10))
            for _ in range(10):
                a, dist = rng.uniform(0, 2 * np.pi), rng.uniform(3.2, 13)
                points.append((h.x + dist * np.cos(a), h.y + dist * np.sin(a), 0.0, 0.0))
        iy, ix = np.nonzero(d.image > 0.35)
        for i in rng.integers(0, len(ix), 70):
            points.append((ix[i] + rng.uniform(-6, 6), iy[i] + rng.uniform(-6, 6), 0.0, 0.0))
        for x, y, label, r in points:
            xi, yi = int(round(x)), int(round(y))
            if not (0 <= xi < d.image.shape[1] and 0 <= yi < d.image.shape[0]):
                continue
            if label == 0 and any((xi - h.x) ** 2 + (yi - h.y) ** 2 < 2.8**2 for h in d.holes):
                continue
            xs.append(padded[yi : yi + PATCH, xi : xi + PATCH].ravel())
            labels.append((label, r))
    return np.array(xs, np.float32), np.array(labels, np.float32)


def mine(weights, seed: int, drawings: int, scanned_share: float):
    """Patches the current model wrongly calls a hole, to train against."""
    rng = np.random.default_rng(seed)
    xs = []
    for _ in range(drawings):
        d = random_drawing(rng, scanned=rng.random() < scanned_share)
        padded = np.pad(d.image, HALF)
        for h, _ in detect(weights, d.image, 0.3):
            if all((h.x - t.x) ** 2 + (h.y - t.y) ** 2 > 16 for t in d.holes):
                for dx, dy in rng.integers(-2, 3, (12, 2)):
                    xi = int(np.clip(round(h.x) + dx, 0, d.image.shape[1] - 1))
                    yi = int(np.clip(round(h.y) + dy, 0, d.image.shape[0] - 1))
                    xs.append(padded[yi : yi + PATCH, xi : xi + PATCH].ravel())
    x = np.array(xs, np.float32).reshape(-1, PATCH * PATCH)
    return x, np.zeros((len(x), 2), np.float32)


def train(version: str, drawings: int, scanned_share: float, epochs: int, seed: int = 1, rounds: int = 3):
    x, y = dataset(seed, drawings, scanned_share)
    for round_no in range(rounds):
        weights = fit(version, x, y, epochs, seed)
        if round_no < rounds - 1:
            hard_x, hard_y = mine(weights, seed + 100 + round_no, drawings // 2, scanned_share)
            print(version, "round", round_no, "hard negatives", len(hard_x), flush=True)
            x, y = np.concatenate([x, hard_x]), np.concatenate([y, hard_y])
    WEIGHTS.mkdir(exist_ok=True)
    np.savez_compressed(WEIGHTS / f"{version}.npz", **{k: a.astype(np.float16) for k, a in weights.items()})


def fit(version: str, x, y, epochs: int, seed: int):
    rng = np.random.default_rng(seed)
    sizes = [PATCH * PATCH, 96, 48, 2]
    w = {}
    for i in range(1, 4):
        w[f"w{i}"] = (rng.standard_normal((sizes[i - 1], sizes[i])) * np.sqrt(2 / sizes[i - 1])).astype(np.float32)
        w[f"b{i}"] = np.zeros(sizes[i], np.float32)
    m = {k: np.zeros_like(v) for k, v in w.items()}
    v = {k: np.zeros_like(val) for k, val in w.items()}
    step = 0
    for epoch in range(epochs):
        order = rng.permutation(len(x))
        lr = 1e-3 * (0.2 if epoch > epochs * 0.7 else 1.0)
        for start in range(0, len(x), 256):
            idx = order[start : start + 256]
            out, acts = forward(w, x[idx])
            prob = 1 / (1 + np.exp(-np.clip(out[:, 0], -30, 30)))
            grad = np.zeros_like(out)
            grad[:, 0] = (prob - y[idx, 0]) / len(idx)
            grad[:, 1] = 4 * y[idx, 0] * (out[:, 1] - y[idx, 1]) / len(idx)
            g = {}
            for i in (3, 2, 1):
                g[f"w{i}"] = acts[i - 1].T @ grad + 1e-4 * w[f"w{i}"]
                g[f"b{i}"] = grad.sum(axis=0)
                if i > 1:
                    grad = (grad @ w[f"w{i}"].T) * (acts[i - 1] > 0)
            step += 1
            for k in w:
                m[k] = 0.9 * m[k] + 0.1 * g[k]
                v[k] = 0.999 * v[k] + 0.001 * g[k] ** 2
                w[k] -= lr * (m[k] / (1 - 0.9**step)) / (np.sqrt(v[k] / (1 - 0.999**step)) + 1e-8)
    return w


if __name__ == "__main__":
    train("v1", drawings=500, scanned_share=0.0, epochs=8)
    train("v2", drawings=1400, scanned_share=0.6, epochs=14)
