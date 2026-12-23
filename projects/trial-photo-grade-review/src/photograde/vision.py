"""Photo quality gate, frown-line measurement and a small grading model."""

from dataclasses import dataclass

import numpy as np
from scipy import ndimage
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import cohen_kappa_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .synth import photo

# Frown-line region between the brows.
ROI = (slice(50, 165), slice(85, 175))
MIN_SHARPNESS = 1.8
BRIGHTNESS = (130.0, 215.0)


def quality(img: np.ndarray) -> dict:
    f = img.astype(float)
    sharpness = float(np.std(ndimage.laplace(f[ROI])))
    brightness = float(np.median(f))
    faults = []
    if brightness < BRIGHTNESS[0]:
        faults.append("underexposed")
    elif brightness > BRIGHTNESS[1]:
        faults.append("overexposed")
    elif sharpness < MIN_SHARPNESS:
        faults.append("blurred")
    return {"sharpness": round(sharpness, 1), "brightness": round(brightness, 1), "faults": faults}


def ridge(img: np.ndarray) -> np.ndarray:
    """Response of thin dark vertical lines: horizontal second derivative at line scale."""
    return ndimage.gaussian_filter(img.astype(float), sigma=(3.0, 2.0), order=(0, 2))


def line_mask(img: np.ndarray) -> np.ndarray:
    mask = np.zeros(img.shape, bool)
    mask[ROI] = ridge(img)[ROI] > 0.6
    labels, n = ndimage.label(mask)
    for i, box in enumerate(ndimage.find_objects(labels), 1):
        if i <= n and box[0].stop - box[0].start < 18:
            mask[labels == i] = False
    return mask


def features(img: np.ndarray) -> list[float]:
    r = ridge(img)[ROI]
    mask = line_mask(img)[ROI]
    depth = float(r[mask].mean()) if mask.any() else 0.0
    length = float(mask.any(axis=1).sum()) / mask.shape[0]
    peak = float(np.percentile(r, 97))
    return [depth, length, peak]


@dataclass
class Grader:
    model: object
    agreement: float
    kappa: float
    n_train: int
    n_test: int

    def grade(self, img: np.ndarray) -> tuple[int, float]:
        p = self.model.predict_proba([features(img)])[0]
        i = int(np.argmax(p))
        return int(self.model.classes_[i]), round(float(p[i]), 2)


def train(n_train: int = 320, n_test: int = 200) -> Grader:
    def batch(start: int, n: int):
        y = [i % 4 for i in range(n)]
        return [features(photo(start + i, g)) for i, g in enumerate(y)], y

    x, y = batch(10_000, n_train)
    xt, yt = batch(20_000, n_test)
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(x, y)
    pred = model.predict(xt)
    return Grader(
        model=model,
        agreement=round(float(np.mean(pred == np.array(yt))), 3),
        kappa=round(float(cohen_kappa_score(yt, pred, weights="quadratic")), 3),
        n_train=n_train,
        n_test=n_test,
    )
