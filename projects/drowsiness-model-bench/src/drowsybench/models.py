"""Runs the packaged ONNX binaries. No training framework is needed at run time."""

import hashlib
import json
from functools import cache
from pathlib import Path

import numpy as np
import onnxruntime as ort

ART = Path(__file__).parent / "artifacts"
MODELS = {
    "logreg": {"label": "Logistic regression on eye measures", "input": "features"},
    "trees": {"label": "Gradient boosted trees on eye measures", "input": "features"},
    "cnn": {"label": "1D convolutional network on the signal", "input": "sequence"},
    "gru": {"label": "Recurrent network (GRU) on the signal", "input": "sequence"},
    "transformer": {"label": "Small Transformer on the signal", "input": "sequence"},
}


def report() -> dict:
    return json.loads((ART / "report.json").read_text())


def path(name: str, variant: str = "float32") -> Path:
    if name not in MODELS or variant not in ("float32", "int8"):
        raise KeyError(f"{name}/{variant}")
    p = ART / f"{name}.{variant}.onnx"
    if not p.exists():
        raise KeyError(f"{name} has no {variant} package")
    return p


@cache
def session(name: str, variant: str = "float32") -> ort.InferenceSession:
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    return ort.InferenceSession(str(path(name, variant)), opts, providers=["CPUExecutionProvider"])


def predict(name: str, seqs: np.ndarray, feats: np.ndarray, variant: str = "float32"):
    """Returns drowsy probability per window, and the embedding for networks (else None)."""
    s = session(name, variant)
    if MODELS[name]["input"] == "features":
        out = s.run(["probabilities"], {"x": feats.astype(np.float32)})[0]
        return out[:, 1].astype(float), None
    logit, emb = s.run(["logit", "embedding"], {"x": seqs.astype(np.float32)})
    return 1 / (1 + np.exp(-logit.reshape(-1).astype(float))), emb


def sha256(name: str, variant: str) -> str:
    return hashlib.sha256(path(name, variant).read_bytes()).hexdigest()
