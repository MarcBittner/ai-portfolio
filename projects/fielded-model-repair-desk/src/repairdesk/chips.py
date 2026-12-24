"""Invented overhead image chips: 24 x 24 grey pixels, one vessel or none in the middle."""
from dataclasses import dataclass

import numpy as np

SIZE = 24
BLOCK = 250
CLASSES = ["cargo", "tanker", "fishing", "no vessel"]
HOME_MIX = (0.34, 0.30, 0.08, 0.28)


@dataclass(frozen=True)
class Conditions:
    """What the camera and the traffic are like when a batch is taken."""

    gain: float = 1.0
    offset: float = 0.0
    noise: float = 0.0
    blur: int = 0
    mix: tuple[float, ...] = HOME_MIX
    refit: float = 0.0  # share of cargo vessels with covered decks, a look the model never saw


HOME = Conditions()


def draw(n: int, seed: int, c: Conditions = HOME) -> tuple[np.ndarray, np.ndarray]:
    """n chips and their true class numbers. The same seed always gives the same chips."""
    rng = np.random.default_rng(seed)
    # In blocks, because the drawing needs some thirty times the memory of its result.
    parts = [_draw(min(BLOCK, n - i), rng, c) for i in range(0, n, BLOCK)]
    return np.concatenate([x for x, _ in parts]), np.concatenate([y for _, y in parts])


def _draw(n: int, rng: np.random.Generator, c: Conditions) -> tuple[np.ndarray, np.ndarray]:
    mix = np.asarray(c.mix, float)
    y = rng.choice(len(CLASSES), size=n, p=mix / mix.sum())
    covered = rng.random(n) < c.refit

    axis = np.arange(SIZE) - (SIZE - 1) / 2
    yy, xx = np.meshgrid(axis, axis, indexing="ij")

    def per_chip(low, high):
        return rng.uniform(low, high, n)[:, None, None]

    turn = per_chip(-0.3, 0.3)
    dx, dy = per_chip(-1.2, 1.2), per_chip(-1.2, 1.2)
    along = (xx - dx) * np.cos(turn) + (yy - dy) * np.sin(turn)
    across = -(xx - dx) * np.sin(turn) + (yy - dy) * np.cos(turn)

    swell = per_chip(0.01, 0.045) * np.sin(per_chip(0.3, 0.9) * xx + per_chip(0.3, 0.9) * yy + per_chip(0, 6.3))
    chip = per_chip(0.24, 0.32) + swell

    big = (y <= 1)[:, None, None]
    half_len = np.where(big, per_chip(7.5, 10.5), per_chip(2.0, 4.2))
    half_wid = np.where(big, per_chip(2.0, 3.2), per_chip(0.9, 1.6))
    hull = _edge(half_len - np.abs(along)) * _edge(half_wid - np.abs(across))
    deck = np.where(big, per_chip(0.12, 0.26), per_chip(0.10, 0.34))

    open_cargo = ((y == 0) & ~covered)[:, None, None]
    closed_cargo = ((y == 0) & covered)[:, None, None]
    tanker = (y == 1)[:, None, None]
    stacks = per_chip(0.07, 0.20) * np.sign(np.sin(per_chip(1.5, 2.1) * along + per_chip(0, 6.3)))
    pipe = per_chip(0.05, 0.16) * (np.abs(across) < 0.8)
    rails = per_chip(0.10, 0.18) * (np.abs(np.abs(across) - half_wid + 0.7) < 0.7)
    bridge = big * per_chip(0.10, 0.25) * (along < -half_len + 2.5)
    vessel = hull * (deck + open_cargo * stacks + tanker * pipe + closed_cargo * rails + bridge)

    crest = per_chip(0.05, 0.34) * np.exp(-((along / per_chip(0.8, 3.5)) ** 2 + (across / per_chip(0.6, 1.5)) ** 2))
    chip = chip + np.where((y == 3)[:, None, None], crest, vessel)
    for _ in range(c.blur):
        chip = _soften(chip)
    chip = c.gain * chip + c.offset + rng.normal(0, 0.03 + c.noise, chip.shape)
    return np.clip(chip, 0, 1).astype(np.float32), y


def _edge(distance: np.ndarray) -> np.ndarray:
    return np.clip(distance + 0.5, 0, 1)


def _soften(chip: np.ndarray) -> np.ndarray:
    for ax in (1, 2):
        chip = (np.roll(chip, 1, ax) + chip + np.roll(chip, -1, ax)) / 3
    return chip
