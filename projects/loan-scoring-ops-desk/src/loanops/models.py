from functools import lru_cache

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import roc_auc_score

from . import data, features

CUTOFF = 0.30
# Per-request model time assumed by the queue simulation, in ms. The forest walks many more trees.
SERVICE_MS = {"v3 boosted trees": 38.0, "v4 large forest": 125.0}
CHAMPION, CHALLENGER = SERVICE_MS


def table(n, seed, lag_min=0.0):
    people = data.borrowers(n, seed)
    ev = features.by_borrower(data.events(people, seed))
    x = np.array([features.row(p, ev[p["id"]], lag_min) for p in people], dtype=float)
    return people, x


def labels(people, seed):
    rng = np.random.default_rng(seed + 2)
    return np.array([int(rng.random() < data.default_probability(p)) for p in people])


@lru_cache(maxsize=1)
def trained():
    people, x = table(5000, 7)
    y = labels(people, 7)
    return {
        CHAMPION: GradientBoostingClassifier(n_estimators=90, max_depth=3, random_state=0).fit(x, y),
        CHALLENGER: RandomForestClassifier(n_estimators=120, min_samples_leaf=8, random_state=0).fit(x, y),
    }


def score(name, x):
    return trained()[name].predict_proba(x)[:, 1]


def auc(y, p):
    return float(roc_auc_score(y, p))
