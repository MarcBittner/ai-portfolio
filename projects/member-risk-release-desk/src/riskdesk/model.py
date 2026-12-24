"""Training, holdout evaluation, release gates and drift."""

import time

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import SPECS, Warehouse

ALGORITHMS = {"logistic": "Logistic regression", "boosted": "Gradient-boosted trees"}
MAX_CALIBRATION_ERROR = 0.04
MAX_GROUP_GAP = 0.12
MAX_SCORE_SECONDS = 2.0
PSI_LIMIT = 0.2
BATCH_ROWS = 100_000


def _estimator(algorithm: str):
    if algorithm == "boosted":
        return HistGradientBoostingClassifier(max_iter=60, max_depth=3, learning_rate=0.1, random_state=0)
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))


def recall_at_capacity(y, score, group, capacity: float) -> float:
    """Of the members in the group who had the outcome, the share reached when the team contacts the top slice of the whole plan."""
    cut = np.quantile(score, 1 - capacity)
    positive = group & (y == 1)
    return float((score[positive] >= cut).mean()) if positive.any() else 0.0


def calibration_error(y, score) -> float:
    bins = np.array_split(np.argsort(score, kind="stable"), 10)
    return float(sum(len(b) * abs(score[b].mean() - y[b].mean()) for b in bins) / len(y))


def psi(expected, actual) -> float:
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, 11)[1:-1]))
    a = np.bincount(np.searchsorted(edges, expected, side="right"), minlength=len(edges) + 1) / len(expected)
    b = np.bincount(np.searchsorted(edges, actual, side="right"), minlength=len(edges) + 1) / len(actual)
    a, b = np.clip(a, 1e-4, None), np.clip(b, 1e-4, None)
    return float(((b - a) * np.log(b / a)).sum())


class Model:
    def __init__(self, wh: Warehouse, key: str, algorithm: str, leaky: bool, train_cohort: int = 0):
        self.key, self.algorithm, self.leaky, self.train_cohort = key, algorithm, leaky, train_cohort
        x, self.names, mask = wh.frame(train_cohort, leaky)
        y = wh.labels[key][mask]
        order = np.random.default_rng(5).permutation(len(y))
        cut = int(len(y) * 0.7)
        self.train_rows, self.hold_rows = order[:cut], order[cut:]
        self.estimator = _estimator(algorithm).fit(x[self.train_rows], y[self.train_rows])
        self.train_x = x[self.train_rows]
        self.metrics = self.evaluate(x[self.hold_rows], y[self.hold_rows])

    def score(self, x):
        return self.estimator.predict_proba(x)[:, 1]

    def evaluate(self, x, y) -> dict:
        spec = SPECS[self.key]
        s = self.score(x)
        col = self.names.index
        groups = {
            "Urban": x[:, col("rural")] == 0,
            "Rural": x[:, col("rural")] == 1,
            "English": x[:, col("spanish")] == 0,
            "Spanish": x[:, col("spanish")] == 1,
        }
        recall = {g: round(recall_at_capacity(y, s, m, spec.capacity), 3) for g, m in groups.items()}
        top = s >= np.quantile(s, 1 - spec.capacity)
        return {
            "rows": int(len(y)),
            "rate": round(float(y.mean()), 3),
            "auc": round(float(roc_auc_score(y, s)), 3),
            "calibration_error": round(calibration_error(y, s), 3),
            "precision_at_capacity": round(float(y[top].mean()), 3),
            "recall_by_group": recall,
            "group_gap": round(max(abs(recall["Urban"] - recall["Rural"]), abs(recall["English"] - recall["Spanish"])), 3),
        }

    def score_seconds(self) -> float:
        batch = np.resize(self.train_x, (BATCH_ROWS, self.train_x.shape[1]))
        start = time.perf_counter()
        self.score(batch)
        return round(time.perf_counter() - start, 3)


def gates(wh: Warehouse, candidate: Model, serving: Model | None) -> list[dict]:
    spec = SPECS[candidate.key]
    m = candidate.metrics
    leaking = wh.leaking_columns(candidate.leaky)
    seconds = candidate.score_seconds()
    out = [
        ("leakage", "Uses only claims known on the scoring date", not leaking,
         "No column changes when later claims are removed" if not leaking else "Uses future claims: " + ", ".join(leaking)),
        ("auc", f"Ranks members well enough (AUC at least {spec.floor:.2f})", m["auc"] >= spec.floor, f"AUC {m['auc']:.3f}"),
    ]
    if serving:
        x, _, mask = wh.frame(candidate.train_cohort, serving.leaky)
        y = wh.labels[candidate.key][mask]
        current = serving.evaluate(x[candidate.hold_rows], y[candidate.hold_rows])["auc"]
        out.append(("beats", "No worse than the serving model on the same members", m["auc"] >= current - 0.005,
                    f"candidate {m['auc']:.3f}, serving {current:.3f}"))
    speed = f"Scores {BATCH_ROWS:,} members within {MAX_SCORE_SECONDS:.0f} seconds"
    out += [
        ("calibration", f"Probabilities are calibrated (error at most {MAX_CALIBRATION_ERROR:.2f})",
         m["calibration_error"] <= MAX_CALIBRATION_ERROR, f"error {m['calibration_error']:.3f}"),
        ("fairness", f"Reaches groups evenly (recall gap at most {MAX_GROUP_GAP:.2f})", m["group_gap"] <= MAX_GROUP_GAP,
         f"largest gap {m['group_gap']:.3f}"),
        ("speed", speed, seconds <= MAX_SCORE_SECONDS, f"{seconds:.3f} s"),
    ]
    return [{"id": i, "label": label, "pass": bool(ok), "detail": detail} for i, label, ok, detail in out]
