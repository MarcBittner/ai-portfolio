from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler

from .data import COOLING_OFF_DAYS

FEATURES = {
    "days_since_contact": "no contact for {v:.0f} days",
    "survey_reschedules": "site survey reschedules: {v:.0f}",
    "financing_resubmits": "financing send-backs: {v:.0f}",
    "permit_wait_days": "waiting {v:.0f} days on permit",
    "savings_pct": "projected bill saving only {v:.0f}%",
}
MIN_GAIN = 0.01


def finished(rows: list[dict]) -> list[dict]:
    kept = [r for r in rows if r["status"] in ("installed", "cancelled")
            and not (r["status"] == "cancelled" and r["close_day"] <= COOLING_OFF_DAYS)]
    return sorted(kept, key=lambda r: (r["signed_on"], r["id"]))


def split(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Newest quarter by signing date is held out, so the score is on projects signed after the training ones."""
    ordered = finished(rows)
    cut = int(len(ordered) * 0.75)
    return ordered[:cut], ordered[cut:]


def matrix(rows: list[dict]) -> np.ndarray:
    return np.array([[r[f] for f in FEATURES] for r in rows], dtype=float)


class Model:
    def __init__(self, version: str, train: list[dict]):
        self.version = version
        self.trained_on = len(train)
        x = matrix(train)
        self.scaler = StandardScaler().fit(x)
        self.fit = LogisticRegression(max_iter=1000).fit(
            self.scaler.transform(x), [r["status"] == "cancelled" for r in train])

    def predict(self, rows: list[dict]) -> np.ndarray:
        return self.fit.predict_proba(self.scaler.transform(matrix(rows)))[:, 1]

    def reasons(self, row: dict) -> list[str]:
        push = self.fit.coef_[0] * self.scaler.transform(matrix([row]))[0]
        names = list(FEATURES)
        order = np.argsort(push)[::-1]
        return [FEATURES[names[i]].format(v=row[names[i]]) for i in order[:2] if push[i] > 0.15]

    def score(self, rows: list[dict]) -> dict:
        y = np.array([r["status"] == "cancelled" for r in rows])
        p = self.predict(rows)
        top = np.argsort(p)[::-1][: max(1, len(rows) // 5)]
        return {
            "auc": round(float(roc_auc_score(y, p)), 3),
            "brier": round(float(brier_score_loss(y, p)), 3),
            "caught_top_fifth": round(100 * float(y[top].sum()) / max(1, int(y.sum()))),
            "projects": len(rows),
        }


def psi(before: list[float], after: list[float]) -> float:
    edges = np.unique(np.quantile(before, np.linspace(0, 1, 6)))[1:-1]
    share = [np.clip(np.bincount(np.searchsorted(edges, v, side="right"), minlength=len(edges) + 1) / len(v), 1e-3, None)
             for v in (before, after)]
    return round(float(np.sum((share[1] - share[0]) * np.log(share[1] / share[0]))), 3)


def drift(before: list[dict], after: list[dict]) -> list[dict]:
    out = []
    for f in FEATURES:
        value = psi([r[f] for r in before], [r[f] for r in after])
        out.append({"feature": f, "before": round(float(np.mean([r[f] for r in before])), 1),
                    "after": round(float(np.mean([r[f] for r in after])), 1), "psi": value, "moved": value >= 0.2})
    return out
