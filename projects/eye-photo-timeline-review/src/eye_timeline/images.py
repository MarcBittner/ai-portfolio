"""Synthetic eye photos drawn from a few parameters. No real eyes are used anywhere."""
from __future__ import annotations

import math
import random
import struct
import zlib
from dataclasses import asdict, dataclass

W, H = 192, 128
Pixel = tuple[int, int, int]


@dataclass(frozen=True)
class Shot:
    redness: float = 0.15
    spot: float = 0.0
    light: float = 1.0
    blur: int = 0
    warmth: float = 0.0
    seed: int = 1

    def dict(self) -> dict:
        return asdict(self)


def render(shot: Shot) -> list[list[Pixel]]:
    rng = random.Random(shot.seed)
    cx, cy = W / 2 + rng.uniform(-4, 4), H / 2 + rng.uniform(-3, 3)
    vessels = []
    for _ in range(int(6 + shot.redness * 40)):
        side = rng.choice((-1, 1))
        x, y = cx + side * rng.uniform(34, 70), cy + rng.uniform(-24, 24)
        for _ in range(26):
            vessels.append((int(x), int(y)))
            x -= side * 0.9
            y += rng.uniform(-0.9, 0.9)
    veins = set(vessels)
    spot_x, spot_y, spot_r = cx + 11, cy + 9, shot.spot * 11
    img = []
    for y in range(H):
        row = []
        for x in range(W):
            dx, dy = x - cx, y - cy
            lid = (dx / 82) ** 2 + (dy / 42) ** 2
            if lid > 1:
                r, g, b = 196, 145, 122
            else:
                d = math.hypot(dx, dy)
                if d < 13:
                    r, g, b = 18, 14, 14
                elif d < 31:
                    k = 14 * math.sin(math.atan2(dy, dx) * 17)
                    r, g, b = 92 + k, 66 + k * 0.7, 44 + k * 0.4
                else:
                    flush = shot.redness * (0.35 + 0.65 * min(1.0, abs(dx) / 70))
                    r, g, b = 232, 230 - 92 * flush, 226 - 94 * flush
                    if (x, y) in veins:
                        r, g, b = 188, 80 - 30 * shot.redness, 78 - 30 * shot.redness
                if spot_r and math.hypot(x - spot_x, y - spot_y) < spot_r:
                    r, g, b = 205, 204, 192
                if math.hypot(dx + 10, dy + 10) < 3.2:
                    r, g, b = 226, 226, 226
            n = rng.uniform(-6, 6)
            row.append(
                tuple(
                    max(0, min(255, int(c * shot.light + n)))
                    for c in (r * (1 + 0.02 * shot.warmth), g * (1 - 0.04 * shot.warmth), b * (1 - 0.2 * shot.warmth))
                )
            )
        img.append(row)
    for _ in range(shot.blur):
        img = _box_blur(img)
    return img


def _box_blur(img: list[list[Pixel]]) -> list[list[Pixel]]:
    out = []
    for y in range(H):
        row = []
        for x in range(W):
            px = [
                img[j][i]
                for j in range(max(0, y - 1), min(H, y + 2))
                for i in range(max(0, x - 1), min(W, x + 2))
            ]
            row.append(tuple(sum(p[c] for p in px) // len(px) for c in range(3)))
        out.append(row)
    return out


def png(img: list[list[Pixel]]) -> bytes:
    raw = b"".join(b"\x00" + bytes(c for p in row for c in p) for row in img)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", len(img[0]), len(img), 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )
