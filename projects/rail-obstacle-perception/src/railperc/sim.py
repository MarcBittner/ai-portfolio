"""Seeded renderer: a forward camera frame, its per-pixel labels and a horizontal lidar scan."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

W, H = 160, 96
FOCAL = 600.0
HORIZON = 30
CAM_HEIGHT = 3.0
GAUGE = 1.435
CORRIDOR_HALF = 1.8
CONDITIONS = ("clear", "fog", "rain", "night", "glare")
CLASSES = ("background", "person", "vehicle", "animal", "debris")
SIZES = {"person": (0.6, 1.75), "vehicle": (2.0, 1.6), "animal": (1.4, 1.1), "debris": (1.1, 0.6)}
LIDAR_RANGE = {"clear": 180.0, "fog": 80.0, "rain": 115.0, "night": 180.0, "glare": 180.0}


@dataclass
class Obstacle:
    kind: str
    distance: float
    lateral: float

    @property
    def in_corridor(self) -> bool:
        return abs(self.lateral) - SIZES[self.kind][0] / 2 <= CORRIDOR_HALF


@dataclass
class Frame:
    image: np.ndarray
    mask: np.ndarray
    lidar: np.ndarray
    obstacles: list[Obstacle]
    condition: str


def project(lateral: float, distance: float, height: float = 0.0) -> tuple[float, float]:
    return W / 2 + FOCAL * lateral / distance, HORIZON + FOCAL * (CAM_HEIGHT - height) / distance


def _ellipse(yy, xx, cy, cx, ry, rx):
    return ((yy - cy) / max(ry, 0.8)) ** 2 + ((xx - cx) / max(rx, 0.8)) ** 2 <= 1.0


def _shape(kind: str, u: float, v: float, wpx: float, hpx: float, yy, xx) -> np.ndarray:
    if kind == "person":
        head = _ellipse(yy, xx, v - 0.88 * hpx, u, 0.12 * hpx, 0.25 * wpx)
        torso = _ellipse(yy, xx, v - 0.56 * hpx, u, 0.25 * hpx, 0.5 * wpx)
        legs = (yy <= v) & (yy > v - 0.4 * hpx) & (np.abs(np.abs(xx - u) - 0.22 * wpx) <= max(0.6, 0.16 * wpx))
        return head | torso | legs
    if kind == "vehicle":
        body = (yy <= v - 0.12 * hpx) & (yy >= v - 0.65 * hpx) & (np.abs(xx - u) <= wpx / 2)
        cab = (yy < v - 0.65 * hpx) & (yy >= v - hpx) & (np.abs(xx - u) <= 0.32 * wpx)
        wheels = (yy <= v) & (yy > v - 0.12 * hpx) & (np.abs(np.abs(xx - u) - 0.33 * wpx) <= 0.12 * wpx)
        return body | cab | wheels
    if kind == "animal":
        body = _ellipse(yy, xx, v - 0.62 * hpx, u, 0.24 * hpx, 0.42 * wpx)
        head = _ellipse(yy, xx, v - 0.85 * hpx, u + 0.42 * wpx, 0.15 * hpx, 0.14 * wpx)
        legs = (yy <= v) & (yy > v - 0.5 * hpx) & (np.abs(np.abs(xx - u) - 0.27 * wpx) <= max(0.6, 0.06 * wpx))
        return body | head | legs
    rock = _ellipse(yy, xx, v - 0.4 * hpx, u - 0.15 * wpx, 0.45 * hpx, 0.35 * wpx)
    beam = (np.abs(yy - (v - 0.2 * hpx - 0.35 * (xx - u) * hpx / max(wpx, 1))) <= max(0.7, 0.16 * hpx))
    return rock | (beam & (np.abs(xx - u) <= wpx / 2) & (yy <= v))


def random_obstacles(rng: np.random.Generator) -> list[Obstacle]:
    out = []
    for _ in range(int(rng.choice([0, 1, 2], p=[0.2, 0.6, 0.2]))):
        kind = CLASSES[int(rng.integers(1, len(CLASSES)))]
        distance = float(rng.uniform(32, 165))
        inside = rng.random() < 0.65
        lateral = float(rng.uniform(-1.4, 1.4) if inside else rng.choice([-1, 1]) * rng.uniform(3.4, 5.5))
        if all(abs(distance - o.distance) > 15 or abs(lateral - o.lateral) > 3 for o in out):
            out.append(Obstacle(kind, distance, lateral))
    return out


def _background(rng: np.random.Generator, yy, xx) -> np.ndarray:
    img = np.zeros((H, W, 3), np.float32)
    sky = yy < HORIZON
    img[sky] = np.array([0.62, 0.70, 0.80]) + rng.uniform(-0.06, 0.06)
    ground = np.array([0.34, 0.33, 0.24]) + rng.uniform(-0.06, 0.06, 3)
    img[~sky] = ground
    depth = FOCAL * CAM_HEIGHT / np.maximum(yy - HORIZON, 0.5)
    lateral = (xx - W / 2) * depth / FOCAL
    ballast = (~sky) & (np.abs(lateral) <= 1.9)
    img[ballast] = np.array([0.44, 0.40, 0.37]) + rng.uniform(-0.05, 0.05)
    phase = rng.uniform(0, 4)
    sleeper = ballast & (np.abs(lateral) <= 1.25) & (((depth + phase) % 4.0) < 1.4) & (depth < 90)
    img[sleeper] *= 0.62
    for side in (-1, 1):
        rail = (~sky) & (np.abs(lateral - side * GAUGE / 2) <= np.maximum(0.07, 0.6 * depth / FOCAL))
        img[rail] = [0.72, 0.72, 0.74]
    for _ in range(int(rng.integers(2, 8))):
        d = float(rng.uniform(45, 190))
        x = float(rng.choice([-1, 1]) * rng.uniform(5.0, 12.0))
        u, v = project(x, d)
        hpx = FOCAL * rng.uniform(2.5, 6.0) / d
        post = (np.abs(xx - u) <= max(0.7, FOCAL * 0.15 / d)) & (yy <= v) & (yy >= v - hpx)
        img[post] = np.array([0.20, 0.22, 0.17]) + rng.uniform(-0.05, 0.08)
    return img


def render(seed: int, condition: str, obstacles: list[Obstacle] | None = None) -> Frame:
    if condition not in CONDITIONS:
        raise ValueError(f"unknown condition {condition!r}")
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    drawn = random_obstacles(rng) if obstacles is None else list(obstacles)
    rng = np.random.default_rng(seed + 1)
    img = _background(rng, yy, xx)
    mask = np.zeros((H, W), np.int64)
    scan = np.zeros(W, np.float32)
    reach = LIDAR_RANGE[condition]
    for index, o in enumerate(sorted(drawn, key=lambda o: -o.distance)):
        look = np.random.default_rng(seed + 100 + index)
        width, height = SIZES[o.kind]
        u, v = project(o.lateral, o.distance)
        wpx, hpx = FOCAL * width / o.distance, FOCAL * height / o.distance
        shape = _shape(o.kind, u, v, wpx, hpx, yy, xx)
        palette = {"person": [0.85, 0.45, 0.12], "vehicle": [0.20, 0.30, 0.62],
                   "animal": [0.42, 0.24, 0.13], "debris": [0.20, 0.19, 0.19]}[o.kind]
        colour = np.clip(np.array(palette) + look.uniform(-0.12, 0.12, 3), 0, 1)
        img[shape] = colour
        mask[shape] = CLASSES.index(o.kind)
        cols = np.arange(max(0, int(u - wpx / 2)), min(W, int(np.ceil(u + wpx / 2))))
        if o.distance <= reach:
            keep = cols[look.random(len(cols)) < (0.95 if condition in ("clear", "night", "glare") else 0.8)]
            scan[keep] = o.distance + look.normal(0, 0.25, len(keep))
    if condition == "rain":
        spray = rng.integers(0, W, 5)
        scan[spray] = rng.uniform(8, 60, 5)
    img = img + rng.normal(0, 0.015, img.shape)
    depth = np.where(yy > HORIZON, FOCAL * CAM_HEIGHT / np.maximum(yy - HORIZON, 0.5), 400.0)
    if condition == "fog":
        visible = np.exp(-depth / rng.uniform(75, 140))[..., None]
        img = img * visible + 0.72 * (1 - visible)
    elif condition == "rain":
        img = 0.72 * img + 0.12
        for _ in range(140):
            x, y = int(rng.integers(0, W - 3)), int(rng.integers(0, H - 8))
            for k in range(int(rng.integers(3, 8))):
                img[y + k, x + k // 3] = img[y + k, x + k // 3] * 0.4 + 0.5
        img += rng.normal(0, 0.04, img.shape)
    elif condition == "night":
        beam = np.exp(-((xx - W / 2) / 55.0) ** 2) * np.clip(1.15 - depth / 150.0, 0, 1)
        img = img * (0.09 + 0.62 * beam)[..., None] + rng.normal(0, 0.028, img.shape)
    elif condition == "glare":
        cx, cy = rng.uniform(35, 125), rng.uniform(10, 45)
        halo = np.exp(-(((xx - cx) / 38.0) ** 2 + ((yy - cy) / 26.0) ** 2))[..., None]
        img = img + halo * rng.uniform(0.6, 0.95) * np.array([1.0, 0.92, 0.7])
    return Frame(np.clip(img, 0, 1).astype(np.float32), mask, scan, drawn, condition)
