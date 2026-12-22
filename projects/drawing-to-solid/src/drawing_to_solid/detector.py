"""A small neural network that finds holes in the pixels of a drawing."""

from pathlib import Path

import numpy as np

from .drawings import Hole

PATCH = 25
HALF = PATCH // 2
WEIGHTS = Path(__file__).parent / "weights"


def forward(weights: dict, x: np.ndarray) -> tuple[np.ndarray, list[np.ndarray]]:
    acts = [x]
    for i in range(1, 3):
        acts.append(np.maximum(acts[-1] @ weights[f"w{i}"] + weights[f"b{i}"], 0))
    return acts[-1] @ weights["w3"] + weights["b3"], acts


def load(version: str) -> dict:
    with np.load(WEIGHTS / f"{version}.npz") as z:
        return {k: z[k].astype(np.float32) for k in z.files}


def _score(weights, padded, xs, ys):
    windows = np.lib.stride_tricks.sliding_window_view(padded, (PATCH, PATCH))
    probs, radii = [], []
    for start in range(0, len(xs), 4096):
        sl = slice(start, start + 4096)
        x = windows[ys[sl], xs[sl]].reshape(len(xs[sl]), -1)
        out, _ = forward(weights, x)
        probs.append(1 / (1 + np.exp(-np.clip(out[:, 0], -30, 30))))
        radii.append(out[:, 1] * 10)
    return np.concatenate(probs), np.concatenate(radii)


def detect(weights: dict, image: np.ndarray, threshold: float = 0.8) -> list[tuple[Hole, float]]:
    h, w = image.shape
    padded = np.pad(image.astype(np.float32), HALF)
    ys, xs = np.mgrid[0:h:2, 0:w:2]
    ys, xs = ys.ravel(), xs.ravel()
    probs, _ = _score(weights, padded, xs, ys)
    found: list[tuple[Hole, float]] = []
    order = np.argsort(-probs)
    for i in order[probs[order] >= threshold * 0.75]:
        x, y = int(xs[i]), int(ys[i])
        if any((x - f.x) ** 2 + (y - f.y) ** 2 < max(f.r + 4, 9) ** 2 for f, _ in found):
            continue
        dy, dx = np.mgrid[-2:3, -2:3]
        nx = np.clip(x + dx.ravel(), 0, w - 1)
        ny = np.clip(y + dy.ravel(), 0, h - 1)
        p, r = _score(weights, padded, nx, ny)
        best = p >= p.max() * 0.9
        weight = p[best]
        if float(p.max()) < threshold:
            continue
        hole = Hole(
            float(np.average(nx[best], weights=weight)),
            float(np.average(ny[best], weights=weight)),
            float(np.clip(np.average(r[best], weights=weight), 3, 12)),
        )
        if any((hole.x - f.x) ** 2 + (hole.y - f.y) ** 2 < max(f.r, 7) ** 2 for f, _ in found):
            continue
        found.append((hole, float(p.max())))
    return found


def refine_radius(image: np.ndarray, hole: Hole) -> Hole:
    """Snap centre and radius to the ink ring around the network's estimate."""
    angles = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    offsets = np.arange(-2, 2.01, 0.5)
    cx = hole.x + offsets[:, None, None, None]
    cy = hole.y + offsets[None, :, None, None]
    rr = hole.r + offsets[None, None, :, None]
    px = np.clip(np.rint(cx + rr * np.cos(angles)).astype(int), 0, image.shape[1] - 1)
    py = np.clip(np.rint(cy + rr * np.sin(angles)).astype(int), 0, image.shape[0] - 1)
    support = (image[py, px] > 0.35).mean(axis=-1)
    best = np.argwhere(support >= support.max() - 0.02).mean(axis=0)
    i, j, k = best
    step = 0.5
    return Hole(hole.x - 2 + i * step, hole.y - 2 + j * step, hole.r - 2 + k * step)


def ring_support(image: np.ndarray, hole: Hole) -> float:
    angles = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    hits = np.zeros(48, bool)
    for dr in (-1, 0, 1):
        px = np.clip(np.rint(hole.x + (hole.r + dr) * np.cos(angles)).astype(int), 0, image.shape[1] - 1)
        py = np.clip(np.rint(hole.y + (hole.r + dr) * np.sin(angles)).astype(int), 0, image.shape[0] - 1)
        hits |= image[py, px] > 0.35
    return float(hits.mean())


def find_outline(image: np.ndarray) -> tuple[int, int, int, int]:
    """The plate edge is the only two-pixel-wide straight line; dimension lines are one pixel."""
    ink = image > 0.35
    ink = ink | np.roll(ink, 1, 0) & np.roll(ink, -1, 0) | np.roll(ink, 1, 1) & np.roll(ink, -1, 1)
    thick_v = ink[:, :-1] & ink[:, 1:]
    thick_h = ink[:-1, :] & ink[1:, :]
    cols = np.flatnonzero(thick_v.sum(axis=0) > image.shape[0] * 0.35)
    rows = np.flatnonzero(thick_h.sum(axis=1) > image.shape[1] * 0.35)
    if len(cols) < 2 or len(rows) < 2 or cols[-1] - cols[0] < 40 or rows[-1] - rows[0] < 40:
        raise ValueError("No plate outline found. Use a top view with a solid rectangular edge.")
    return int(cols[0]), int(rows[0]), int(cols[-1]), int(rows[-1])
