"""Synthetic top-view drawings. 0 is paper, 1 is ink."""

from dataclasses import dataclass, field

import numpy as np

WIDTH, HEIGHT = 360, 260


@dataclass
class Hole:
    x: float
    y: float
    r: float


@dataclass
class Drawing:
    image: np.ndarray
    holes: list[Hole]
    box: tuple[int, int, int, int]
    plate_width_mm: float = 160.0
    thickness_mm: float = 10.0
    name: str = ""
    meta: dict = field(default_factory=dict)


def _dot(img, x, y, size=1):
    xi, yi = np.rint(x).astype(int), np.rint(y).astype(int)
    for dx in range(size):
        for dy in range(size):
            keep = (xi + dx >= 0) & (xi + dx < img.shape[1]) & (yi + dy >= 0) & (yi + dy < img.shape[0])
            img[yi[keep] + dy, xi[keep] + dx] = 1.0


def line(img, x0, y0, x1, y1, size=1, dash=0):
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    t = np.linspace(0, 1, n)
    if dash:
        t = t[(np.arange(n) % (dash + 3)) < dash]
    _dot(img, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, size)


def circle(img, x, y, r, size=1):
    a = np.linspace(0, 2 * np.pi, int(2 * np.pi * r * 2) + 8)
    _dot(img, x + r * np.cos(a), y + r * np.sin(a), size)


def _lettering(img, rng, x, y):
    for i in range(int(rng.integers(2, 6))):
        px = x + i * 6
        for _ in range(3):
            line(img, px + rng.integers(0, 4), y + rng.integers(0, 7), px + rng.integers(0, 4), y + rng.integers(0, 7))


def degrade(img, rng, strength=1.0):
    """What a flatbed scan does to a print: broken lines, soft edges, specks."""
    out = img.copy()
    out[(rng.random(out.shape) < 0.13 * strength) & (out > 0)] = 0.0
    soft = out.copy()
    for axis in (0, 1):
        for shift in (-1, 1):
            soft = np.maximum(soft, np.roll(out, shift, axis) * (rng.random(out.shape) < 0.3 * strength))
    soft = soft * rng.uniform(0.6, 1.0, out.shape)
    soft[rng.random(out.shape) < 0.012 * strength] = 0.8
    return soft.astype(np.float32)


def place_holes(rng, box, count, rmin=4.0, rmax=10.0):
    x0, y0, x1, y1 = box
    holes: list[Hole] = []
    for _ in range(count * 40):
        if len(holes) == count:
            break
        r = float(rng.uniform(rmin, rmax))
        x = float(rng.uniform(x0 + r + 7, x1 - r - 7))
        y = float(rng.uniform(y0 + r + 7, y1 - r - 7))
        if all((x - h.x) ** 2 + (y - h.y) ** 2 > (r + h.r + 9) ** 2 for h in holes):
            holes.append(Hole(x, y, r))
    return holes


def draw(box, holes, rng, scanned=False) -> np.ndarray:
    img = np.zeros((HEIGHT, WIDTH), np.float32)
    x0, y0, x1, y1 = box
    for a, b, c, d in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
        line(img, a, b, c, d, size=2)
    for h in holes:
        circle(img, h.x, h.y, h.r)
        arm = h.r + rng.uniform(2, 6)
        if rng.random() < 0.8:
            line(img, h.x - arm, h.y, h.x + arm, h.y, dash=5)
            line(img, h.x, h.y - arm, h.x, h.y + arm, dash=5)
    line(img, x0, y1 + 16, x1, y1 + 16)
    line(img, x0, y1 + 4, x0, y1 + 20)
    line(img, x1, y1 + 4, x1, y1 + 20)
    line(img, x1 + 16, y0, x1 + 16, y1)
    _lettering(img, rng, (x0 + x1) // 2 - 12, y1 + 20)
    _lettering(img, rng, min(x1 + 20, WIDTH - 32), (y0 + y1) // 2)
    for _ in range(int(rng.integers(0, 3))):
        _lettering(img, rng, int(rng.integers(5, WIDTH - 40)), int(rng.integers(2, max(3, y0 - 10))))
    # square cut-out marks and leaders: things a detector must not call a hole
    for _ in range(int(rng.integers(0, 3))):
        s = int(rng.integers(8, 16))
        px, py = int(rng.integers(x0 + 4, x1 - s - 4)), int(rng.integers(y0 + 4, y1 - s - 4))
        if all(abs(h.x - px - s / 2) > h.r + s or abs(h.y - py - s / 2) > h.r + s for h in holes):
            for a, b, c, d in ((0, 0, s, 0), (0, s, s, s), (0, 0, 0, s), (s, 0, s, s)):
                line(img, px + a, py + b, px + c, py + d)
    return degrade(img, rng) if scanned else img


def random_drawing(rng, scanned=False, count=None) -> Drawing:
    x0, y0 = int(rng.integers(20, 50)), int(rng.integers(22, 40))
    x1, y1 = int(rng.integers(250, 320)), int(rng.integers(180, 225))
    box = (x0, y0, x1, y1)
    holes = place_holes(rng, box, int(rng.integers(3, 9)) if count is None else count)
    return Drawing(draw(box, holes, rng, scanned), holes, box)


def samples() -> dict[str, Drawing]:
    def make(name, seed, box, holes, width_mm, t_mm, scanned):
        rng = np.random.default_rng(seed)
        holes = [Hole(*h) for h in holes]
        return Drawing(draw(box, holes, rng, scanned), holes, box, width_mm, t_mm, name)

    box = (40, 34, 300, 204)
    motor = [(70, 64, 7), (270, 64, 7), (70, 174, 7), (270, 174, 7), (170, 119, 10)]
    cover = [(68, 60, 6), (170, 56, 6), (272, 60, 6), (68, 178, 6), (170, 182, 6), (272, 178, 6), (130, 119, 9.5),
             (212, 119, 9.5)]
    vent = [(72 + 39 * i, 66 + 53 * j, 5 + (i + j) % 2) for i in range(6) for j in range(3)]
    return {
        "motor-plate": make("Motor mounting plate (CAD export)", 3, box, motor, 130.0, 8.0, False),
        "scanned-cover": make("Gearbox cover (scanned paper print)", 11, box, cover, 195.0, 12.0, True),
        "vent-panel": make("Vent panel (scanned, 18 holes)", 27, box, vent, 260.0, 3.0, True),
    }
