"""Seeded synthetic street-camera frames: real RGB pixels plus ground-truth boxes."""

from __future__ import annotations

import random
import struct
from dataclasses import dataclass
from functools import lru_cache

W, H = 64, 40
CLASSES = ("vehicle", "pedestrian", "sign")
CONDITIONS = ("day", "night", "fog")
CAMERAS = ("north-gate", "loading-dock", "crossing-4", "depot")
SIZE = 480
CORRUPT = frozenset({77, 301, 412})


@dataclass(frozen=True)
class Box:
    label: str
    x: int
    y: int
    w: int
    h: int


@dataclass(frozen=True)
class Sample:
    id: int
    camera: str
    condition: str
    truth: tuple[Box, ...]
    pixels: bytes | None


class DecodeError(Exception):
    pass


def _overlaps(a: Box, b: Box) -> bool:
    return not (
        a.x + a.w + 1 < b.x or b.x + b.w + 1 < a.x or a.y + a.h + 1 < b.y or b.y + b.h + 1 < a.y
    )


@lru_cache(maxsize=SIZE)
def sample(i: int) -> Sample:
    rng = random.Random(9000 + i)
    condition = rng.choices(CONDITIONS, weights=(6, 3, 1))[0]
    camera = rng.choice(CAMERAS)
    boxes: list[Box] = []
    for _ in range(rng.choice((0, 1, 1, 2, 2, 3))):
        label = rng.choices(CLASSES, weights=(5, 4, 2))[0]
        if label == "vehicle":
            w, h = rng.randint(12, 18), rng.randint(6, 8)
        elif label == "pedestrian":
            w, h = rng.randint(3, 4), rng.randint(9, 13)
        else:
            w = h = rng.randint(4, 6)
        for _try in range(20):
            box = Box(label, rng.randint(1, W - w - 2), rng.randint(1, H - h - 2), w, h)
            if not any(_overlaps(box, other) for other in boxes):
                boxes.append(box)
                break
    gain = {"day": 1.0, "night": 0.34, "fog": 1.0}[condition]
    fog = 0.62 if condition == "fog" else 0.0
    px = bytearray(W * H * 3)
    base = rng.randint(92, 118)
    for y in range(H):
        for x in range(W):
            g = base + rng.randint(-7, 7)
            colour = (g, g, g + 4)
            for b in boxes:
                if b.x <= x < b.x + b.w and b.y <= y < b.y + b.h:
                    colour = {
                        "vehicle": (40, 80, 205),
                        "pedestrian": (205, 60, 55),
                        "sign": (225, 195, 30),
                    }[b.label]
                    n = rng.randint(-12, 12)
                    colour = tuple(c + n for c in colour)
            o = (y * W + x) * 3
            for k in range(3):
                v = colour[k] * (1 - fog) + 190 * fog
                px[o + k] = max(0, min(255, int(v * gain)))
    return Sample(i, camera, condition, tuple(boxes), None if i in CORRUPT else bytes(px))


def decode(i: int) -> Sample:
    s = sample(i)
    if s.pixels is None:
        raise DecodeError(f"frame {i}: truncated file in object storage")
    return s


def bmp(i: int) -> bytes:
    s = sample(i)
    px = s.pixels or bytes(W * H * 3)
    pad = (4 - (W * 3) % 4) % 4
    rows = bytearray()
    for y in range(H - 1, -1, -1):
        for x in range(W):
            r, g, b = px[(y * W + x) * 3 : (y * W + x) * 3 + 3]
            rows += bytes((b, g, r))
        rows += bytes(pad)
    header = struct.pack("<2sIHHI", b"BM", 54 + len(rows), 0, 0, 54)
    info = struct.pack("<IiiHHIIiiII", 40, W, H, 1, 24, 0, len(rows), 2835, 2835, 0, 0)
    return header + info + bytes(rows)
