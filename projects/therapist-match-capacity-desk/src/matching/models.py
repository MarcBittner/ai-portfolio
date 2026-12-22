"""Model registry and promotion gate. A new model is one entry in CANDIDATES."""
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURES

MIN_GAIN = 0.005
MAX_CALIBRATION_ERROR = 0.05


class Rules:
    """The hand-written scorecard most teams start with."""

    def fit(self, X, y):
        return self

    def predict_proba(self, X):
        p = 0.3 + 0.25 * X[:, 0] + 0.05 * X[:, 1]
        return np.column_stack([1 - p, p])


CANDIDATES = {
    "rules": ("Hand-written rules", Rules, []),
    "logistic": ("Logistic regression", lambda: make_pipeline(StandardScaler(), LogisticRegression()), []),
    "boosted": ("Gradient-boosted trees", lambda: GradientBoostingClassifier(n_estimators=80, max_depth=3, learning_rate=0.08, random_state=0), []),
    "neural": ("Small neural network", lambda: make_pipeline(StandardScaler(), MLPClassifier((16, 8), alpha=0.01, max_iter=300, random_state=0)), []),
    "leaky": ("Boosted trees + session count", lambda: GradientBoostingClassifier(n_estimators=30, random_state=0), ["sessions_so_far"]),
}


def calibration_error(y, p, bins=10):
    idx = np.minimum((p * bins).astype(int), bins - 1)
    return float(sum(abs(y[idx == b].mean() - p[idx == b].mean()) * (idx == b).mean() for b in range(bins) if (idx == b).any()))


class Registry:
    def __init__(self, X, y, held, sessions):
        self.X, self.y, self.held, self.sessions = X, y, held, sessions
        self.cache = {}
        self.versions = []
        self.live = None
        self.submit("rules")

    def _train(self, key):
        if key not in self.cache:
            _, make, extra = CANDIDATES[key]
            X = np.hstack([self.X, self.sessions]) if extra else self.X
            model = make().fit(X[~self.held], self.y[~self.held])
            p = model.predict_proba(X[self.held])[:, 1]
            metrics = {"auc": round(float(roc_auc_score(self.y[self.held], p)), 3), "calibration_error": round(calibration_error(self.y[self.held], p), 3)}
            self.cache[key] = (model, metrics)
        return self.cache[key]

    def submit(self, key):
        model, metrics = self._train(key)
        name, _, extra = CANDIDATES[key]
        missing = [f for f in extra if f not in FEATURES]
        live = self.versions[self.live] if self.live is not None else None
        reasons = []
        if missing:
            reasons.append(f"uses {', '.join(missing)}, which does not exist when a new member is matched")
        if metrics["calibration_error"] > MAX_CALIBRATION_ERROR and key != "rules":
            reasons.append(f"calibration error {metrics['calibration_error']} is over {MAX_CALIBRATION_ERROR}")
        if live and metrics["auc"] < live["auc"] + MIN_GAIN:
            reasons.append(f"AUC {metrics['auc']} does not beat the live model's {live['auc']} by {MIN_GAIN}")
        version = {"version": len(self.versions) + 1, "key": key, "name": name, "promoted": not reasons,
                   "reason": "; ".join(reasons) or ("first model" if live is None else "beat the live model on held-out weeks"), **metrics}
        self.versions.append(version)
        if not reasons:
            self.live = len(self.versions) - 1
        return version

    @property
    def live_key(self):
        return self.versions[self.live]["key"]

    def predict(self, rows):
        return self.cache[self.live_key][0].predict_proba(np.array(rows))[:, 1]
