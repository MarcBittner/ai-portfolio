"""Invented forehead photos with frown lines of known depth, plus the usual photo faults."""

import numpy as np
from scipy import ndimage

SIZE = (200, 260)
GRADES = ("none", "mild", "moderate", "severe")


def photo(seed: int, grade: int, fault: str | None = None) -> np.ndarray:
    rng = np.random.default_rng(seed)
    h, w = SIZE
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    light = rng.uniform(-8, 8)
    img = 172 + light + 18 * np.exp(-(((xx - w / 2) / 130) ** 2 + ((yy - 60) / 110) ** 2))
    img += ndimage.gaussian_filter(rng.normal(0, 1, SIZE), 1.0) * 7
    img += ndimage.gaussian_filter(rng.normal(0, 1, SIZE), 9) * 30

    depth = max(0.0, (0.0, 17.0, 31.0, 47.0)[grade] + rng.normal(0, 4.0))
    for side in (-1, 1):
        if depth <= 0:
            break
        x0 = w / 2 + side * rng.uniform(14, 24)
        top, bottom = rng.uniform(55, 75), rng.uniform(135, 160)
        centre = x0 + side * 0.07 * (yy - top) + 2.5 * np.sin(yy / 23 + rng.uniform(0, 6))
        along = np.clip((yy - top) / 14, 0, 1) * np.clip((bottom - yy) / 14, 0, 1)
        img -= depth * rng.uniform(0.85, 1.1) * along * np.exp(-((xx - centre) ** 2) / (2 * 2.6**2))

    for brow in (-1, 1):
        cx = w / 2 + brow * 66
        cy = 172 + 0.004 * (xx - cx) ** 2
        img -= 85 * np.exp(-((yy - cy) ** 2) / 40) * (np.abs(xx - cx) < 46)

    if fault == "blurred":
        img = ndimage.gaussian_filter(img, 3.5)
    elif fault == "underexposed":
        img = img * 0.45
    elif fault == "overexposed":
        img = img * 1.45
    return np.clip(img, 0, 255).astype(np.uint8)
