"""Build step: train the three models, measure each on the test part, save both."""

import csv
import json
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import FixedThresholdClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import data, judge

ALARM_LIMITS = range(1, 21)
# Listed simplest first: on a tie the earlier one is taken.
MODELS = {
    "logistic": ("Weighted sum", "logistic regression",
                 lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))),
    "trees": ("Boosted trees", "many small if-then rules added up",
              lambda: GradientBoostingClassifier(
                  n_estimators=100, max_depth=3, learning_rate=0.05, random_state=0)),
    "network": ("Neural network", "two layers of weighted sums",
                lambda: make_pipeline(StandardScaler(), MLPClassifier(
                    hidden_layer_sizes=(16,), alpha=0.01, max_iter=600, random_state=0))),
}


def thresholded(model, threshold, part):
    return FixedThresholdClassifier(
        FrozenEstimator(model), threshold=threshold, response_method="predict_proba"
    ).fit(part.x, part.y)


def alarm_range(false, pump, day):
    """Resample whole pump-weeks, because false alarms come in runs of days."""
    _, week = np.unique(pump * 1000 + day // 7, return_inverse=True)
    counts = np.bincount(week, weights=false)
    draws = np.random.default_rng(0).integers(0, len(counts), (1000, len(counts)))
    rates = counts[draws].sum(axis=1) / (len(false) / 7) * data.PUMPS
    return np.percentile(rates, [2.5, 97.5])


def measure(model, parts, limit):
    threshold_part, test = parts["threshold"], parts["test"]
    threshold = judge.threshold_for(
        model.predict_proba(threshold_part.x)[:, 1], threshold_part.y == 0,
        len(threshold_part.y) / 7, data.PUMPS, limit)
    flag = thresholded(model, threshold, threshold_part).predict(test.x).astype(bool)
    false = flag & (test.y == 0)
    alarms = float(false.sum() / (len(test.y) / 7) * data.PUMPS)
    low, high = alarm_range(false, test.pump, test.day)
    caught = judge.seen_failures(flag, test.pump, test.day, test.fails)
    seen_low, seen_high = judge.wilson(caught, len(test.fails))
    return {
        "threshold": threshold, "caught": caught, "failures": len(test.fails),
        "seen": 10 * caught / len(test.fails), "seen_lo": 10 * seen_low, "seen_hi": 10 * seen_high,
        "alarms": alarms, "alarms_lo": min(float(low), alarms),
        "alarms_hi": max(float(high), alarms),
    }


def build(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    raw = data.readings()
    with open(out / "readings.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(raw)
        writer.writerows(zip(*raw.values()))
    parts = data.split(data.features(raw))
    models, table, kb = {}, {}, {}
    for key, (_, _, make) in MODELS.items():
        models[key] = make().fit(parts["train"].x, parts["train"].y)
        joblib.dump(models[key], out / f"{key}.joblib")
        kb[key] = (out / f"{key}.joblib").stat().st_size / 1024
    for limit in ALARM_LIMITS:
        table[limit] = {key: measure(model, parts, limit) for key, model in models.items()}
    sizes = {
        name: {"pumps": len(set(part.pump.tolist())), "days": len(part.y),
               "failures": len(part.fails)}
        for name, part in parts.items()
    }
    sample = parts["test"].x[:200].tolist()
    (out / "results.json").write_text(json.dumps(
        {"features": data.FEATURES, "parts": sizes, "kb": kb, "table": table, "sample": sample}))


if __name__ == "__main__":
    build(sys.argv[1])
