"""The present version and the three ways of the new one: LightGBM on the log of the price."""

import datetime as dt
from itertools import product

import lightgbm as lgb
import numpy as np

from training import data as sales
from training.levels import price_levels, to_todays_level

# Huber on the log price: close to the median. LightGBM does not allow monotone limits with its L1 loss.
PARAMS = {
    "objective": "huber", "alpha": 0.1, "learning_rate": 0.05, "verbosity": -1, "seed": 7,
    "deterministic": True, "force_row_wise": True, "num_threads": 1, "feature_pre_filter": False,
    "max_cat_to_onehot": 8, "cat_smooth": 5,
}
DIRECTION = {"miles": -1, "grade": 1}  # more miles never raise the price, a better grade never lowers it

HISTORY_DAYS = {"present": 182, "c1": 730, "c2": 730, "c3": 730}
GRID = [{"num_leaves": leaves, "min_data_in_leaf": small, "rounds": rounds}
        for leaves, small, rounds in product([31, 63], [20, 80], [600, 1200])]
HALF_LIVES = [3, 6, 12]  # months; only for the weighted way


def choices(version):
    if version == "c1":
        return [dict(g, half_life=h) for g, h in product(GRID, HALF_LIVES)]
    return GRID


class Model:
    def __init__(self, booster, words, inputs, levels, old_share):
        self.booster, self.words, self.inputs = booster, words, inputs
        self.levels, self.old_share = levels, old_share

    def predict(self, data):
        return np.exp(self.booster.predict(sales.matrix(data, self.words, self.inputs), num_threads=1))

    def contributions(self, data):
        """One log-scale column for each input and the expected value last; each row sums to the raw score."""
        return self.booster.predict(sales.matrix(data, self.words, self.inputs), pred_contrib=True, num_threads=1)


def training_set(con, version, until, held_from=None):
    since = until - dt.timedelta(HISTORY_DAYS[version])
    return sales.read(con, since, until, held_from=held_from or until)


def targets(train, version):
    """The prices to learn from, and the price levels used to move them (ways two and three only)."""
    price, levels = train["price"].astype(float), None
    if version in ("c2", "c3"):
        levels = price_levels(train, per_kind=version == "c3")
        price = to_todays_level(train, levels)
    return price, levels


def fit(train, version, params, inputs=sales.INPUTS, seed=7, prepared=None):
    """Trains one version on sales it is given; nothing after them is read."""
    price, levels = prepared or targets(train, version)
    weight = 0.5 ** (train["days_old"] / (30.44 * params["half_life"])) if version == "c1" else None
    share = np.ones(len(price)) if weight is None else weight
    old = train["days_old"] > HISTORY_DAYS["present"]
    old_share = {k: float(share[old & (train["kind"] == k)].sum() / share[train["kind"] == k].sum())
                 for k in sorted(set(train["kind"].tolist()))}
    words = sales.vocabulary(train)
    setup = dict(PARAMS, seed=seed, num_leaves=params["num_leaves"], min_data_in_leaf=params["min_data_in_leaf"],
                 monotone_constraints=[DIRECTION.get(name, 0) for name in inputs])
    booster = lgb.train(
        setup,
        lgb.Dataset(sales.matrix(train, words, inputs), np.log(price), weight=weight, feature_name=list(inputs),
                    categorical_feature=[n for n in inputs if n in sales.TEXT_INPUTS], params=setup),
        params["rounds"],
    )
    return Model(booster, words, list(inputs), levels, old_share)


def miss(predicted, paid):
    return 100.0 * np.abs(predicted - paid) / paid


def tune(con, version, cut=sales.CUT, days=28):
    """Picks settings on the last weeks before the cut. The same grid for every version."""
    start = cut - dt.timedelta(days)
    train = training_set(con, version, start)
    weeks = sales.read(con, start, cut)
    prepared = targets(train, version)
    rounds = sorted({p["rounds"] for p in GRID})
    scores = []
    for params in choices(version):
        if params["rounds"] != rounds[-1]:
            continue
        model = fit(train, version, params, prepared=prepared)
        matrix = sales.matrix(weeks, model.words, model.inputs)
        for count in rounds:  # a shorter model is the first trees of the longer one
            predicted = np.exp(model.booster.predict(matrix, num_iteration=count, num_threads=1))
            scores.append((float(miss(predicted, weeks["price"]).mean()), len(scores), dict(params, rounds=count)))
    score, _, params = min(scores)
    return params, score
