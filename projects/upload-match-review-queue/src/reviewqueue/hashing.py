"""File fixtures, exact and perceptual hashes, and a banded index over the known list.

Every image here is a generated abstract pattern. The demo accepts no real uploads.
"""

import hashlib
import math
import random
from dataclasses import dataclass

SIZE = 64
SMALL = 32
LIKELY = 10
BANDS = 11

Image = list[list[int]]


def _clamp(v: float) -> int:
    return max(0, min(255, int(round(v))))


def pattern(seed: int) -> Image:
    rng = random.Random(seed)
    waves = [
        (rng.uniform(0, 3.5), rng.uniform(0, 3.5), rng.uniform(0, math.tau), rng.uniform(15, 45))
        for _ in range(6)
    ]
    blobs = [
        (rng.randrange(SIZE), rng.randrange(SIZE), rng.randrange(6, 20), rng.uniform(-70, 70))
        for _ in range(3)
    ]
    img = []
    for y in range(SIZE):
        row = []
        for x in range(SIZE):
            v = 128.0
            for fx, fy, ph, amp in waves:
                v += amp * math.cos(math.tau * (fx * x + fy * y) / SIZE + ph)
            for bx, by, r, d in blobs:
                if (x - bx) ** 2 + (y - by) ** 2 < r * r:
                    v += d
            row.append(_clamp(v))
        img.append(row)
    return img


def _resample(img: Image, n: int) -> Image:
    h, w = len(img), len(img[0])
    out = []
    for j in range(n):
        y0, y1 = j * h // n, max((j + 1) * h // n, j * h // n + 1)
        row = []
        for i in range(n):
            x0, x1 = i * w // n, max((i + 1) * w // n, i * w // n + 1)
            cells = [img[y][x] for y in range(y0, y1) for x in range(x0, x1)]
            row.append(_clamp(sum(cells) / len(cells)))
        out.append(row)
    return out


def _recompress(img: Image) -> Image:
    rng = random.Random(img[0][0] * 7919 + img[-1][-1])
    return [[_clamp((p + rng.randint(-9, 9)) // 12 * 12 + 6) for p in r] for r in img]


def _brighten(img: Image) -> Image:
    return [[_clamp(p * 1.08 + 22) for p in r] for r in img]


def _resize(img: Image) -> Image:
    return _resample(_resample(img, 40), SIZE)


def _watermark(img: Image) -> Image:
    out = [r[:] for r in img]
    for y in range(SIZE - 11, SIZE - 3):
        for x in range(SIZE - 24, SIZE - 3):
            out[y][x] = 245 if (x // 3 + y // 3) % 2 else 20
    return out


def _crop(img: Image) -> Image:
    cut = SIZE // 8
    return _resample([r[cut:-cut] for r in img[cut:-cut]], SIZE)


def _mirror(img: Image) -> Image:
    return [r[::-1] for r in img]


TRANSFORMS = {
    "original": lambda i: i,
    "recompressed": _recompress,
    "brightened": _brighten,
    "resized": _resize,
    "watermarked": _watermark,
    "cropped": _crop,
    "mirrored": _mirror,
}


def sha256(img: Image) -> str:
    return hashlib.sha256(bytes(p for r in img for p in r)).hexdigest()


_COS = [
    [math.cos(math.pi * (2 * x + 1) * u / (2 * SMALL)) for x in range(SMALL)] for u in range(9)
]


def phash(img: Image) -> int:
    """64-bit DCT hash: low frequencies compared with their median, so small edits move few bits."""
    s = _resample(img, SMALL)
    rows = [[math.fsum(r[x] * _COS[u][x] for x in range(SMALL)) for u in range(8)] for r in s]
    coef = [
        math.fsum(rows[y][u] * _COS[v][y] for y in range(SMALL))
        for v in range(8)
        for u in range(8)
    ]
    ranked = sorted(coef[1:])
    median = ranked[len(ranked) // 2]
    bits = 0
    for i, c in enumerate(coef):
        if i and c > median:
            bits |= 1 << i
    return bits


def distance(a: int, b: int) -> int:
    return (a ^ b).bit_count()


@dataclass(frozen=True)
class Known:
    id: str
    category: str
    priority: int
    seed: int
    sha: str
    phash: int


def _bands(h: int) -> list[tuple[int, int]]:
    # 11 bands: two hashes within distance 10 must agree exactly on at least one (pigeonhole).
    out, shift = [], 0
    for i in range(BANDS):
        width = 6 if i < 9 else 5
        out.append((i, (h >> shift) & ((1 << width) - 1)))
        shift += width
    return out


class KnownList:
    def __init__(self, count: int = 400):
        categories = [("list A: highest priority", 1), ("list B: standard", 2)]
        self.items: dict[str, Known] = {}
        self.by_sha: dict[str, Known] = {}
        self.buckets: dict[tuple[int, int], list[Known]] = {}
        for n in range(count):
            img = pattern(1000 + n)
            category, priority = categories[0 if n % 3 == 0 else 1]
            k = Known(f"K-{n:04d}", category, priority, 1000 + n, sha256(img), phash(img))
            self.items[k.id] = k
            self.by_sha[k.sha] = k
            for band in _bands(k.phash):
                self.buckets.setdefault(band, []).append(k)

    def match(self, img: Image) -> dict:
        digest, h = sha256(img), phash(img)
        candidates = {k.id: k for b in _bands(h) for k in self.buckets.get(b, [])}
        best = min(candidates.values(), key=lambda k: (distance(h, k.phash), k.id), default=None)
        d = distance(h, best.phash) if best else None
        out = {"sha256": digest, "phash": f"{h:016x}", "compared": len(candidates),
               "listed": len(self.items)}
        if digest in self.by_sha:
            k = self.by_sha[digest]
            return out | {"kind": "exact", "known": k.id, "distance": 0, "category": k.category,
                          "priority": k.priority, "known_phash": f"{k.phash:016x}"}
        if best and d <= LIKELY:
            return out | {"kind": "likely", "known": best.id, "distance": d,
                          "category": best.category, "priority": best.priority,
                          "known_phash": f"{best.phash:016x}"}
        return out | {"kind": "none", "known": None, "distance": d, "category": None,
                      "priority": None, "known_phash": None}
