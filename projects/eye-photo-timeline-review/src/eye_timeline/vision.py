"""The photo pipeline: quality gate, find the iris, measure the white of the eye and the cornea."""
from __future__ import annotations

from functools import lru_cache

from .images import H, Shot, W, render

V1, V2 = "v1-raw-colour", "v2-quality-and-white-balance"
VERSIONS = (V1, V2)
PRODUCTION = V2
MIN_SHARPNESS = 15.0
LIGHT_RANGE = (95.0, 200.0)


def _lum(p) -> float:
    return 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]


def _find_iris(lum: list[list[float]], cut: float) -> tuple[float, float]:
    xs, ys, n = 0, 0, 0
    for y in range(H // 4, 3 * H // 4):
        for x in range(W // 4, 3 * W // 4):
            if lum[y][x] < cut:
                xs, ys, n = xs + x, ys + y, n + 1
    return (xs / n, ys / n) if n else (W / 2, H / 2)


@lru_cache(maxsize=512)
def analyse(shot: Shot, version: str = PRODUCTION) -> dict:
    img = render(shot)
    lum = [[_lum(p) for p in row] for row in img]
    mean = sum(map(sum, lum)) / (W * H)
    diffs = [
        abs(4 * lum[y][x] - lum[y - 1][x] - lum[y + 1][x] - lum[y][x - 1] - lum[y][x + 1])
        for y in range(1, H - 1)
        for x in range(1, W - 1)
    ]
    diffs.sort()
    sharp = diffs[int(len(diffs) * 0.97)] / max(mean, 1) * 150
    problems = []
    if version == V2:
        if mean < LIGHT_RANGE[0]:
            problems.append("too dark")
        if mean > LIGHT_RANGE[1]:
            problems.append("overexposed")
        if sharp < MIN_SHARPNESS:
            problems.append("blurry")

    cx, cy = _find_iris(lum, mean * 0.55)
    white, cornea = [], []
    for y in range(H):
        for x in range(W):
            dx, dy = x - cx, y - cy
            d2 = dx * dx + dy * dy
            if d2 > 38**2 and (dx / 72) ** 2 + (dy / 34) ** 2 < 1:
                white.append(img[y][x])
            elif d2 < 29**2:
                cornea.append((x, y))
    gain = (1.0, 1.0, 1.0)
    if version == V2:
        # The glint is a white reference, so a warm lamp does not read as a red eye.
        glint = [img[y][x] for x, y in cornea if (x - cx + 10) ** 2 + (y - cy + 10) ** 2 < 16]
        top = sorted(glint, key=_lum)[-8:]
        if top:
            avg = [sum(p[c] for p in top) / len(top) for c in range(3)]
            gain = tuple(max(avg) / max(a, 1) for a in avg)
    red = 0.0
    for p in white:
        r, g, b = (p[c] * gain[c] for c in range(3))
        red += max(0.0, (r - (g + b) / 2) / max(r, 1))
    red = red / len(white) * 100

    threshold = mean * 0.95 if version == V2 else 150.0
    pale = sum(
        1
        for x, y in cornea
        if lum[y][x] > threshold and (x - cx + 10) ** 2 + (y - cy + 10) ** 2 > 36
    )
    return {
        "version": version,
        "usable": not problems,
        "problems": problems,
        "brightness": round(mean, 1),
        "sharpness": round(sharp, 1),
        "redness": round(red, 1),
        "opacity": round(pale / len(cornea) * 100, 1),
    }
