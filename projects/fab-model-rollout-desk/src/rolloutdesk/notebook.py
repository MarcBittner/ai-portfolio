"""The data scientist's prototype: NumPy features from the named step, then Hotelling's T-squared."""
import numpy as np
from scipy.special import fdtri

SENSORS = ("pressure", "reflected", "helium")
FEATURES = tuple(f"{s} {stat}" for s in SENSORS for stat in ("mean", "spread"))


def features(t, wafer, step, readings) -> tuple[np.ndarray, np.ndarray]:
    """One row per wafer. `readings` has one column per sensor."""
    rows, ids = [], []
    for w in np.unique(wafer):
        main = readings[(wafer == w) & (step == "main etch")]
        rows.append(np.column_stack([main.mean(axis=0), main.std(axis=0, ddof=1)]).ravel())
        ids.append(w)
    return np.array(ids), np.array(rows)


def fit(x: np.ndarray, false_alarm_share: float = 0.002) -> dict:
    """Centre, inverse covariance and alarm limit from good wafers only."""
    n, p = x.shape
    limit = p * (n + 1) * (n - 1) / (n * (n - p)) * fdtri(p, n - p, 1 - false_alarm_share)
    return {"mean": x.mean(axis=0), "inverse": np.linalg.inv(np.cov(x, rowvar=False)), "limit": float(limit)}


def score(x: np.ndarray, model: dict) -> np.ndarray:
    d = x - model["mean"]
    return np.einsum("ij,jk,ik->i", d, model["inverse"], d)
