"""Synthetic drive-log scenarios with a known physical rule, so a model's mistakes can be checked."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

ACTIONS = ("cruise", "slow", "brake")
ACTORS = ("none", "car", "cyclist", "pedestrian", "cone")
SLICES = (
    "highway_follow",
    "city_follow",
    "car_cut_in",
    "cyclist_cut_in_night",
    "occluded_pedestrian",
    "construction_shift",
)
TAIL = ("car_cut_in", "cyclist_cut_in_night", "occluded_pedestrian", "construction_shift")
TRAIN_MIX = (0.52, 0.45, 0.01, 0.005, 0.01, 0.005)
BRAKE_TTC = {"none": 0.0, "car": 2.5, "cyclist": 4.0, "pedestrian": 4.5, "cone": 3.0}
FEATURES = (
    "ego_speed", "gap", "closing", "lateral", "visibility", "wet", "night",
    "is_car", "is_cyclist", "is_pedestrian", "is_cone",
)


@dataclass
class Scenes:
    x: np.ndarray
    action: np.ndarray
    gap_2s: np.ndarray
    slice_id: np.ndarray
    raw: np.ndarray


def _one(kind: str, rng: np.random.Generator):
    night = 0.0
    if kind == "highway_follow":
        actor, speed, gap, closing, lat = "car", rng.uniform(22, 32), rng.uniform(25, 110), rng.normal(0, 4), rng.uniform(-0.8, 0.8)
        vis = rng.uniform(0.7, 1)
    elif kind == "city_follow":
        actor, speed, gap, closing, lat = rng.choice(["car", "none", "cone"], p=[0.7, 0.2, 0.1]), rng.uniform(7, 16), rng.uniform(12, 60), rng.normal(0, 3), rng.uniform(-1.2, 1.2)
        vis = rng.uniform(0.6, 1)
    elif kind == "car_cut_in":
        actor, speed, gap, closing, lat = "car", rng.uniform(15, 28), rng.uniform(8, 22), rng.uniform(3, 8), rng.uniform(-1.4, 1.4)
        vis = rng.uniform(0.6, 1)
    elif kind == "cyclist_cut_in_night":
        actor, speed, gap, closing, lat = "cyclist", rng.uniform(8, 16), rng.uniform(8, 24), rng.uniform(2.5, 6), rng.uniform(-1.4, 1.4)
        vis, night = rng.uniform(0.15, 0.4), 1.0
    elif kind == "occluded_pedestrian":
        actor, speed, gap, closing, lat = "pedestrian", rng.uniform(6, 14), rng.uniform(6, 20), rng.uniform(2.5, 6), rng.uniform(-1.4, 1.4)
        vis = rng.uniform(0.3, 0.7)
    else:
        actor, speed, gap, closing, lat = "cone", rng.uniform(10, 20), rng.uniform(7, 24), rng.uniform(2.5, 6), rng.uniform(-1.4, 1.4)
        vis = rng.uniform(0.5, 1)
    wet = float(rng.random() < 0.25)
    return actor, speed, gap, closing, lat, vis, night, wet


def _label(actor, gap, closing, lat, vis, night, wet):
    if actor == "none" or abs(lat) > 1.5 or closing < 0.3:
        return 0
    ttc = gap / closing
    margin = (1.3 if (night or vis < 0.5) else 1.0) * (1.15 if wet else 1.0)
    brake = BRAKE_TTC[actor] * margin
    if ttc < brake:
        return 2
    return 1 if ttc < brake + 2.0 else 0


def make(n_per_slice: list[int], seed: int) -> Scenes:
    rng = np.random.default_rng(seed)
    rows, acts, fut, sid, raw = [], [], [], [], []
    for si, (kind, n) in enumerate(zip(SLICES, n_per_slice, strict=True)):
        for _ in range(n):
            actor, speed, gap, closing, lat, vis, night, wet = _one(kind, rng)
            cut = kind in TAIL[:2] or kind == "occluded_pedestrian"
            jump = rng.uniform(0.2, 0.5) * gap if cut else 0.0
            gap2 = max(0.0, gap - closing * 2.0 - jump + rng.normal(0, 0.5))
            rows.append([
                speed / 30, gap / 100, closing / 10, lat / 2, vis, wet, night,
                *(float(actor == a) for a in ACTORS[1:]),
            ])
            acts.append(_label(actor, gap, closing, lat, vis, night, wet))
            fut.append(gap2 / 100)
            sid.append(si)
            raw.append([speed, gap, closing, lat, vis, night, wet, ACTORS.index(actor)])
    idx = rng.permutation(len(rows))
    arr = lambda v, t: np.asarray(v, dtype=t)[idx]  # noqa: E731
    return Scenes(arr(rows, float), arr(acts, int), arr(fut, float), arr(sid, int), arr(raw, float))


def train_set(seed: int = 7, total: int = 6000) -> Scenes:
    return make([max(1, round(total * f)) for f in TRAIN_MIX], seed)


def test_set(seed: int = 99, per_slice: int = 200) -> Scenes:
    return make([per_slice] * len(SLICES), seed)


def describe(raw_row) -> str:
    speed, gap, closing, lat, vis, night, wet, actor = raw_row
    parts = [
        f"{ACTORS[int(actor)]} {gap:.0f} m ahead",
        f"closing {closing:.1f} m/s",
        f"ego {speed:.0f} m/s",
        "off-path" if abs(lat) > 1.5 else "in path",
    ]
    if night:
        parts.append("night")
    if vis < 0.5:
        parts.append("low visibility")
    if wet:
        parts.append("wet road")
    return ", ".join(parts)
