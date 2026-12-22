"""Training and scoring, shared by the web app and the SageMaker entry points."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import recall_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import FEATURES

THRESHOLD = 0.25


def matrix(rows: list[dict]) -> np.ndarray:
    # A missing prior_auth is read as "no authorization", which is what a careless feed join does.
    return np.array([[np.log(r["billed_amount"]) if f == "billed_amount" else (r[f] or 0) for f in FEATURES] for r in rows], dtype=float)


def train(rows: list[dict]):
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
    model.fit(matrix(rows), [r["denied"] for r in rows])
    return model


def evaluate(model, rows: list[dict]) -> dict:
    y = [r["denied"] for r in rows]
    p = model.predict_proba(matrix(rows))[:, 1]
    flagged = p >= THRESHOLD
    return {"auc": round(float(roc_auc_score(y, p)), 3), "recall": round(float(recall_score(y, flagged)), 3),
            "flag_rate": round(float(flagged.mean()), 3), "denial_rate": round(float(np.mean(y)), 3), "claims": len(rows)}


def psi(expected: np.ndarray, actual: np.ndarray) -> float:
    """Population stability index. Bins are the training deciles; a two-valued field gets one bin per value."""
    values = np.unique(expected)
    edges = (values[:-1] + values[1:]) / 2 if len(values) <= 10 else np.unique(np.quantile(expected, np.linspace(0.1, 0.9, 9)))
    share = [np.clip(np.bincount(np.searchsorted(edges, x), minlength=len(edges) + 1) / len(x), 1e-4, None) for x in (expected, actual)]
    return float(np.sum((share[1] - share[0]) * np.log(share[1] / share[0])))
