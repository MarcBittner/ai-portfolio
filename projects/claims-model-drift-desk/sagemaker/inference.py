"""Handlers for the SageMaker scikit-learn inference container."""
import json
from pathlib import Path

import joblib

from claimdrift.model import THRESHOLD, matrix


def model_fn(model_dir):
    return joblib.load(Path(model_dir) / "model.joblib")


def input_fn(body, content_type="application/json"):
    if content_type != "application/json":
        raise ValueError(f"unsupported content type {content_type}")
    return json.loads(body)


def predict_fn(rows, model):
    return [{"claim_id": r["claim_id"], "denial_risk": round(float(p), 3), "flag": bool(p >= THRESHOLD)}
            for r, p in zip(rows, model.predict_proba(matrix(rows))[:, 1], strict=True)]
