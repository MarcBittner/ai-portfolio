from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import EXPERIMENT_WEEK, FEATURES, WEEKS, feature_matrix, lifecycle_state

HORIZON = 4


def gbm(small: bool = False):
    if small:
        return HistGradientBoostingClassifier(max_iter=40, learning_rate=0.06, max_depth=2, min_samples_leaf=60, l2_regularization=2.0, random_state=0)
    return HistGradientBoostingClassifier(max_iter=60, learning_rate=0.06, max_depth=3, min_samples_leaf=150, l2_regularization=5.0, random_state=0)


def survival_curve(model, x_row: np.ndarray, weeks: int = 8) -> np.ndarray:
    surv = [1.0]
    for k in range(weeks):
        row = x_row.copy()
        row[0] = x_row[0] + k
        h = model.predict_proba(row.reshape(1, -1))[0, 1]
        surv.append(surv[-1] * (1 - h))
    return np.array(surv)


def churn_within(model, x: np.ndarray) -> np.ndarray:
    return model.predict_proba(x)[:, 1]


def kaplan_meier(world: dict) -> list[float]:
    cw = world["churn_week"]
    out, s = [1.0], 1.0
    for t in range(1, WEEKS + 1):
        at_risk = int((cw >= t).sum())
        s *= 1 - (int((cw == t).sum()) / at_risk if at_risk else 0)
        out.append(round(s, 4))
    return out


def snapshot(world: dict, week: int, ids: np.ndarray | None = None):
    p = world["panel"]
    m = p[:, 1] == week
    if ids is not None:
        m &= np.isin(p[:, 0], ids)
    rows = p[m]
    x = feature_matrix(p)[m]
    cid = rows[:, 0].astype(int)
    y = ((world["churn_week"][cid] > week) & (world["churn_week"][cid] <= week + HORIZON)).astype(int)
    return cid, x, y


@dataclass
class Bundle:
    version: str
    hazard: object
    risk: object
    reason: object
    uplift_t: object
    uplift_c: object
    metrics: dict


def uplift_data(world: dict, ids: np.ndarray):
    cid, x, _ = snapshot(world, EXPERIMENT_WEEK, ids)
    cw = world["churn_week"][cid]
    gone = (cw > EXPERIMENT_WEEK) & (cw <= EXPERIMENT_WEEK + 6)
    return cid, x, world["treated"][cid], gone.astype(int)


def reason_data(world: dict, ids: np.ndarray):
    p = world["panel"]
    gone = (p[:, 7] == 1) & np.isin(p[:, 0], ids)
    return feature_matrix(p)[gone], world["reason"][p[gone, 0].astype(int)]


def train(world: dict, version: str, test_frac: float = 0.25) -> Bundle:
    n = world["n"]
    ids = np.arange(n)
    cut = int(n * (1 - test_frac))
    tr, te = ids[:cut], ids[cut:]
    p = world["panel"]
    x_all = feature_matrix(p)
    in_tr = np.isin(p[:, 0], tr)
    cw = world["churn_week"][p[:, 0].astype(int)]
    y4 = ((cw > p[:, 1]) & (cw <= p[:, 1] + HORIZON)).astype(int)
    usable = in_tr & (p[:, 1] <= WEEKS - HORIZON)
    risk = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=500)).fit(x_all[usable], y4[usable])
    hazard = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=500)).fit(x_all[in_tr], p[in_tr, 7])

    rx, ry = reason_data(world, tr)
    reason = LogisticRegression(max_iter=400).fit(np.log1p(np.abs(rx)), ry)

    cid, ux, tflag, y = uplift_data(world, tr)
    up_t = gbm(True).fit(ux[tflag], y[tflag])
    up_c = gbm(True).fit(ux[~tflag], y[~tflag])

    b = Bundle(version, hazard, risk, reason, up_t, up_c, {})
    b.metrics = evaluate(b, world, te)
    return b


EVAL_WEEKS = (6, 8, 10, 12)


def pooled(world: dict, ids: np.ndarray | None = None):
    parts = [snapshot(world, w, ids) for w in EVAL_WEEKS]
    return np.concatenate([p[0] for p in parts]), np.vstack([p[1] for p in parts]), np.concatenate([p[2] for p in parts])


def evaluate(b: Bundle, world: dict, ids: np.ndarray) -> dict:
    out = {}
    cid, x, y = pooled(world, ids)
    pr = churn_within(b.risk, x)
    out["logloss"] = round(float(log_loss(y, np.clip(pr, 1e-4, 1 - 1e-4))), 4)
    out["auc"] = round(float(roc_auc_score(y, pr)), 3) if 0 < y.sum() < len(y) else None
    out["brier"] = round(float(brier_score_loss(y, pr)), 4)
    out["mean_predicted"] = round(float(pr.mean()), 3)
    out["mean_actual"] = round(float(y.mean()), 3)
    out["rows"] = int(len(y))
    rx, ry = reason_data(world, ids)
    if len(ry) > 10:
        out["reason_accuracy"] = round(float((b.reason.predict(np.log1p(np.abs(rx))) == ry).mean()), 3)
    return out


def predict_uplift(b: Bundle, x: np.ndarray):
    pt = b.uplift_t.predict_proba(x)[:, 1]
    pc = b.uplift_c.predict_proba(x)[:, 1]
    return pc, pt


def segment(pc: float, uplift: float) -> str:
    if uplift > 0.03:
        return "persuadable"
    if uplift < -0.02:
        return "sleeping dog"
    return "sure thing" if pc < 0.12 else "lost cause"


def lifecycle_matrix(world: dict) -> np.ndarray:
    p = world["panel"]
    skips = feature_matrix(p)[:, 1]
    st = lifecycle_state(skips)
    key = {(int(c), int(t)): int(s) for c, t, s in zip(p[:, 0], p[:, 1], st, strict=True)}
    died = {(int(c), int(t)) for c, t, d in zip(p[:, 0], p[:, 1], p[:, 7], strict=True) if d}
    m = np.zeros((4, 4))
    for (c, t), s in key.items():
        if (c, t) in died:
            m[s, 3] += 1
        elif (c, t + 1) in key:
            m[s, key[(c, t + 1)]] += 1
    m[3, 3] = 1
    rows = m.sum(1, keepdims=True)
    return m / np.where(rows == 0, 1, rows)


def psi(expected: np.ndarray, actual: np.ndarray, bins: int = 6) -> float:
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        edges = np.array([expected.min() - 1e-9, np.median(expected), expected.max() + 1e-9])
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, edges)[0] / len(expected) + 1e-4
    a = np.histogram(actual, edges)[0] / len(actual) + 1e-4
    return float(np.sum((a - e) * np.log(a / e)))


def drift_report(train_x: np.ndarray, live_x: np.ndarray) -> list[dict]:
    rep = []
    for i, name in enumerate(FEATURES):
        if name in ("tenure", "plan_size"):
            continue
        v = psi(train_x[:, i], live_x[:, i])
        rep.append({"feature": name, "psi": round(v, 3), "status": "drift" if v > 0.25 else "watch" if v > 0.1 else "stable"})
    return rep

