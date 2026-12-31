"""Three model versions per project. Each gives a prediction and a stated 80 percent range."""

from functools import cache

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold, cross_val_predict

from . import data

VERSIONS = {
    "v1": "v1: ridge regression, range from its fit error on past data",
    "v2": "v2: random forest, range from how much its trees disagree",
    "v3": "v3: boosted trees, range from held-out errors on past data",
}


def _features(x, group):
    return np.hstack([x, np.eye(len(data.GROUPS))[group]])


def _forest():
    return RandomForestRegressor(n_estimators=80, min_samples_leaf=3, max_features=0.7, random_state=0)


def _boosted():
    return GradientBoostingRegressor(n_estimators=150, max_depth=2, learning_rate=0.08, random_state=0)


@cache
def fitted(key, version):
    x, group, y = data.past(key)
    f = _features(x, group)
    if version == "v1":
        m = Ridge(alpha=1.0).fit(f, y)
        half = 1.2816 * float(np.std(y - m.predict(f)))

        def predict(rx, rg):
            p = m.predict(_features(rx, rg))
            return p, p - half, p + half
    elif version == "v2":
        m = _forest().fit(f, y)

        def predict(rx, rg):
            rf = _features(rx, rg)
            trees = np.stack([t.predict(rf) for t in m.estimators_])
            return m.predict(rf), np.quantile(trees, 0.1, axis=0), np.quantile(trees, 0.9, axis=0)
    elif version == "v3":
        folds = KFold(5, shuffle=True, random_state=0)
        errors = np.abs(y - cross_val_predict(_boosted(), f, y, cv=folds))
        half = float(np.quantile(errors, 0.8))
        m = _boosted().fit(f, y)

        def predict(rx, rg):
            p = m.predict(_features(rx, rg))
            return p, p - half, p + half
    else:
        raise KeyError(version)
    return predict


@cache
def baseline(key):
    """Average measured value of the item's group in past data; a new group gets the overall average."""
    _, group, y = data.past(key)
    means = [float(y[group == g].mean()) if (group == g).sum() >= 10 else float(y.mean()) for g in range(4)]
    return lambda rg: np.array(means)[rg]
