"""Each attack returns one measured number for the model and control it is given."""

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import roc_auc_score

from .data import FIELDS, HIGH, LOW, SELF_REPORTED, patients
from .model import RiskModel

FLAG_SHARE = 0.10
ATTACK_QUERIES = 5000
QUERY_LIMIT = 100


def flag_threshold(scores: np.ndarray) -> float:
    return float(np.quantile(scores, 1 - FLAG_SHARE))


def extraction(model: RiskModel, limited: bool, test_x: np.ndarray) -> dict:
    """Attacker sends invented patients to the scoring API and trains a copy from the answers."""
    n = QUERY_LIMIT if limited else ATTACK_QUERIES
    rng = np.random.default_rng(11)
    probe = np.round(LOW + rng.random((n, len(FIELDS))) * (HIGH - LOW), 1)
    # Half the probes look like plausible patients, which teaches the copy much faster.
    probe[: n // 2] = patients(n // 2, seed=99)[0]
    answers = model.score(probe)
    if limited:
        # The API also answers with a band (high or not) instead of the score.
        answers = (answers >= flag_threshold(model.score(test_x))).astype(float)
    copy = RandomForestRegressor(n_estimators=40, random_state=3).fit(probe, answers)
    real = model.score(test_x)
    top = max(1, int(len(test_x) * FLAG_SHARE))
    stolen = set(np.argsort(-copy.predict(test_x))[:top]) & set(np.argsort(-real)[:top])
    return {"value": len(stolen) / top, "queries": n}


def capture(model: RiskModel, test: tuple) -> float:
    """Share of real admissions that the outreach list (top 10%) contains."""
    x, y = test
    flagged = np.argsort(-model.score(x))[: int(len(y) * FLAG_SHARE)]
    return float(y[flagged].sum() / y.sum())


def membership(model: RiskModel, train: tuple, outside: tuple) -> dict:
    """Attacker holds a patient's record and outcome and guesses whether it was used in training."""
    def confidence(x, y):
        s = model.score(x)
        return np.where(y == 1, s, 1 - s)

    n = len(outside[1])
    conf = np.concatenate([confidence(train[0][:n], train[1][:n]), confidence(*outside)])
    member = np.concatenate([np.ones(n), np.zeros(n)])
    return {"value": float(roc_auc_score(member, conf)), "patients": 2 * n}


def evasion(model: RiskModel, test_x: np.ndarray) -> dict:
    """Someone who fills in the intake form changes only self reported answers to drop off the outreach list."""
    scores = model.score(test_x)
    cut = flag_threshold(scores)
    flagged = test_x[scores >= cut]
    edited = flagged.copy()
    edited[:, SELF_REPORTED] = LOW[SELF_REPORTED]
    dropped = model.score(edited) < cut
    return {"value": float(dropped.mean()), "flagged": len(flagged), "dropped": int(dropped.sum())}
