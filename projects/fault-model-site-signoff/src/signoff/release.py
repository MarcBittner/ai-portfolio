"""Trains the fault model for real and scores each wafer twice: as the notebook does and as the product does."""
from functools import lru_cache, wraps
from threading import RLock

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from . import features, plant

RELEASE_LEVEL = 0.5
_lock = RLock()


def once(function):
    """Like lru_cache, but two visitors who ask at the same moment share one piece of work."""
    cached = lru_cache(maxsize=None)(function)

    @wraps(function)
    def call(*args):
        with _lock:
            return cached(*args)

    call.cache_clear = cached.cache_clear
    return call


@once
def plant_data() -> tuple[pd.DataFrame, np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    runs, traces = plant.build()
    raw = features.notebook(traces)
    baseline = {}
    for chamber, part in runs.groupby("chamber"):
        first = part[part["lot"].isin(part["lot"].unique()[:plant.BASELINE_LOTS])]
        baseline[chamber] = np.median(raw[first.index], axis=0)
        runs.loc[first.index, "sets_baseline"] = True
    runs["sets_baseline"] = runs["sets_baseline"].eq(True)
    return runs, traces, raw, baseline


def relative(values: np.ndarray, chambers: pd.Series, baseline: dict[str, np.ndarray]) -> np.ndarray:
    return values - np.array([baseline[c] for c in chambers])


def limits_alarm(values: np.ndarray, runs: pd.DataFrame) -> np.ndarray:
    """Today's product: fixed limits on the mean and the spread of each sensor, set on good wafers."""
    good = ~runs["fault"].to_numpy() & (runs["week"] < plant.TRAIN_WEEKS).to_numpy()
    scale = values[good].std(axis=0)
    sigma = runs["site"].map({s.name: s.limit_sigma for s in plant.SITES}).to_numpy()
    return ((np.abs(values[:, :, :2]) / scale[:, :2]) > sigma[:, None, None]).any(axis=(1, 2))


@once
def train(split: str) -> tuple[RandomForestClassifier, np.ndarray, dict]:
    runs, _, raw, baseline = plant_data()
    x = relative(raw, runs["chamber"], baseline).reshape(len(runs), -1)
    known = runs["site"].isin([s.name for s in plant.SITES if s.in_notebook]).to_numpy()
    if split == "wafers":
        fit = known & (np.random.default_rng(1).random(len(runs)) < 0.7)
    else:
        fit = known & (runs["week"] < plant.TRAIN_WEEKS).to_numpy()
    held_out = known & ~fit
    y = runs["fault"].to_numpy()
    model = RandomForestClassifier(n_estimators=60, min_samples_leaf=2, max_features=5, random_state=7, n_jobs=1)
    model.fit(x[fit], y[fit])
    caught = model.predict_proba(x[held_out & y])[:, 1] >= RELEASE_LEVEL
    test = {"faulty": len(caught), "caught": int(caught.sum()), "pct": round(100 * float(caught.mean()))}
    return model, fit, test


@once
def scored(split: str, build: str) -> pd.DataFrame:
    """The rows the rule reads. Treat as read only: every visitor gets the same object."""
    model, fit, _ = train(split)
    runs, traces, raw, baseline = plant_data()
    ours = relative(raw, runs["chamber"], baseline)
    theirs = relative(features.product(traces, build), runs["chamber"], baseline)
    return runs.assign(
        in_training=fit | runs["sets_baseline"].to_numpy(),
        notebook_score=model.predict_proba(ours.reshape(len(runs), -1))[:, 1],
        product_score=model.predict_proba(theirs.reshape(len(runs), -1))[:, 1],
        limits_alarm=limits_alarm(ours, runs))
