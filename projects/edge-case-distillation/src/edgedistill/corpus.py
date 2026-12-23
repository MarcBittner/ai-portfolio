"""Synthetic drive-log clips: camera, lidar and ego-motion feature vectors generated from a fixed seed."""

from dataclasses import dataclass

import numpy as np

COMMON = [
    "Lane keeping",
    "Stopped at a red light",
    "Pedestrian waiting at the kerb",
    "Cyclist riding in the bike lane",
    "Shadow or road patch",
    "Parked emergency vehicle",
    "Parked construction truck",
]
RARE = [
    ("Pedestrian steps out from behind a parked van", 2),
    ("Cyclist cuts across the lane", 3),
    ("Debris in the driving lane", 4),
    ("Emergency vehicle approaching from behind", 5),
    ("Road worker hand-signalling traffic", 6),
]
EVENTS = COMMON + [name for name, _ in RARE]
RARE_IDS = list(range(len(COMMON), len(EVENTS)))
CONDITIONS = ["day", "night", "rain"]
CITIES = ["Harbor district", "Old town", "Airport loop", "Ring road"]

LATENT, CAMERA, LIDAR, MOTION = 24, 64, 32, 16
WIDTH = CAMERA + LIDAR + MOTION


@dataclass
class Clips:
    x: np.ndarray
    z: np.ndarray
    y: np.ndarray
    cond: np.ndarray
    city: np.ndarray

    def __len__(self) -> int:
        return len(self.y)


def _world():
    rng = np.random.default_rng(7)
    proto = rng.normal(0, 1.0, (len(EVENTS), LATENT))
    # Each rare event sits close to an everyday look-alike, which is what makes it hard to mine.
    for i, (_, twin) in enumerate(RARE):
        proto[len(COMMON) + i] = proto[twin] + rng.normal(0, 0.35, LATENT)
    mix = [rng.normal(0, 0.35, (LATENT, d)) for d in (CAMERA, LIDAR, MOTION)]
    shift = rng.normal(0, 0.7, (len(CONDITIONS), CAMERA))
    shift[0] = 0
    return proto, mix, shift


def make(n: int, seed: int, rare_share: float = 0.012, conditions=(0.6, 0.22, 0.18)) -> Clips:
    rng = np.random.default_rng(seed)
    proto, mix, shift = _world()
    common_p = np.array([0.34, 0.2, 0.13, 0.12, 0.09, 0.06, 0.06])
    common_p = common_p * (1 - rare_share * len(RARE))
    p = np.concatenate([common_p, np.full(len(RARE), rare_share)])
    y = rng.choice(len(EVENTS), n, p=p / p.sum())
    cond = rng.choice(len(CONDITIONS), n, p=conditions)
    city = rng.integers(0, len(CITIES), n)
    z = proto[y] + rng.normal(0, 0.35, (n, LATENT))
    gain = np.array([1.0, 0.6, 0.8])[cond][:, None]
    camera = np.tanh(z @ mix[0] * gain + shift[cond]) + rng.normal(0, 0.8, (n, CAMERA))
    lidar_noise = np.array([0.2, 0.2, 0.5])[cond][:, None]
    lidar = np.tanh(z @ mix[1]) + rng.normal(0, 1, (n, LIDAR)) * lidar_noise
    motion = np.tanh(z @ mix[2]) + rng.normal(0, 0.8, (n, MOTION))
    x = np.concatenate([camera, lidar, motion], axis=1).astype("float32")
    return Clips(x, z.astype("float32"), y, cond, city)
