import numpy as np
from sklearn.ensemble import RandomForestClassifier

from .data import VERIFIED

TREES = 60


class RiskModel:
    """Admission risk score in [0, 1]. The two flags are controls the bench can switch on."""

    def __init__(self, x: np.ndarray, y: np.ndarray, regularized: bool = False, chart_only: bool = False):
        params = {"min_samples_leaf": 30, "max_depth": 8} if regularized else {}
        self.columns = VERIFIED if chart_only else list(range(x.shape[1]))
        self.forest = RandomForestClassifier(n_estimators=TREES, random_state=7, **params).fit(x[:, self.columns], y)

    def score(self, x: np.ndarray) -> np.ndarray:
        return self.forest.predict_proba(x[:, self.columns])[:, 1]
