"""Trains the model on the invented history and writes it as JSON.

Needs scikit-learn (the `dev` extra); the running app does not. `python -m breadrows.train`."""

import json
import math
import random

from breadrows import features, forest, maker

PARAMS = {"learning_rate": 0.05, "max_iter": 300, "max_leaf_nodes": 15, "min_samples_leaf": 50,
          "early_stopping": False, "random_state": 0}


def training_rows():
    """Rows of the 12 shops' clean history, which ends before the till update."""
    X, y, days = [], [], []
    for shop in maker.PAGE_SHOPS:
        records, offers, closed, offline = maker.shop_series(maker.PAGE_SEED, shop)
        history = maker.days(maker.HISTORY_FROM, maker.UPDATE)[:-1]
        for bread in maker.BREADS:
            series = {d: features.NAN if d in offline else float(sum(r[2] for r in records[d] if r[1] == bread))
                      for d in history}
            for day in history[21:]:
                if day in offline or day in closed:
                    continue
                X.append(features.build(series, day, (day.isoformat(), bread) in offers))
                y.append(series[day])
                days.append(day.isoformat())
    return X, y, days


def _fit(X, y):
    from sklearn.ensemble import HistGradientBoostingRegressor

    return HistGradientBoostingRegressor(**PARAMS).fit(X, y)


def export(model):
    trees = []
    for (predictor,) in model._predictors:
        tree = []
        for n in predictor.nodes:
            if n["is_leaf"]:
                tree.append([float(n["value"])])
            else:
                limit = float(n["num_threshold"])
                tree.append([int(n["feature_idx"]), 1e308 if math.isinf(limit) else limit,
                             int(n["left"]), int(n["right"]), int(n["missing_go_to_left"])])
        trees.append(tree)
    return {"baseline": float(model._baseline_prediction[0][0]), "trees": trees}


def fit_for_comparison(count):
    """Rows with and without empty values, and what scikit-learn itself says for them."""
    X, y, _ = training_rows()
    model = _fit(X, y)
    rng = random.Random(5)
    rows = []
    for i in range(count):
        row = list(rng.choice(X))
        if i % 2:
            row = [features.NAN if rng.random() < 0.3 else v for v in row]
        rows.append(row)
    return rows, [float(v) for v in model.predict(rows)]


def judge(X, y, days):
    """Errors on later dates than the training ones, next to "same weekday last week"."""
    from sklearn.model_selection import TimeSeriesSplit

    dates = sorted(set(days))
    folds = []
    for before, after in TimeSeriesSplit(n_splits=5).split(dates):
        seen, ahead = {dates[i] for i in before}, {dates[i] for i in after}
        train = [i for i, d in enumerate(days) if d in seen]
        test = [i for i, d in enumerate(days) if d in ahead and not math.isnan(X[i][1])]
        model = _fit([X[i] for i in train], [y[i] for i in train])
        guesses = model.predict([X[i] for i in test])
        folds.append({
            "from": min(ahead), "to": max(ahead), "rows": len(test),
            "model": sum(abs(g - y[i]) for g, i in zip(guesses, test, strict=True)) / len(test),
            "last_week": sum(abs(X[i][1] - y[i]) for i in test) / len(test),
        })
    return folds


def main():
    X, y, days = training_rows()
    model = export(_fit(X, y))
    (maker.DATA / "model.json").write_text(json.dumps(model, separators=(",", ":")) + "\n")
    forest.Forest.load(maker.DATA / "model.json")
    fit = {"rows": len(y), "from": min(days), "to": max(days), "folds": judge(X, y, days)}
    (maker.DATA / "fit.json").write_text(json.dumps(fit, indent=1) + "\n")
    print(json.dumps(fit, indent=1))


if __name__ == "__main__":
    main()
