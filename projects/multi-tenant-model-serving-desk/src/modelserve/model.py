"""Two versions of one small synthetic solubility model, served behind separate contracts."""

from __future__ import annotations

from dataclasses import dataclass

FEATURES = ("mol_weight", "logp", "hbd", "hba", "tpsa")


@dataclass(frozen=True)
class ModelVersion:
    version: str
    bias: float
    weights: dict[str, float]
    sigma: float


V1 = ModelVersion("1", 0.9, {"mol_weight": -0.004, "logp": -0.55, "hbd": 0.05, "hba": 0.04, "tpsa": -0.002}, 0.0)
V2 = ModelVersion("2", 0.7, {"mol_weight": -0.0035, "logp": -0.5, "hbd": 0.08, "hba": 0.03, "tpsa": -0.004}, 0.45)
VERSIONS = {"1": V1, "2": V2}


def predict(version: str, d: dict[str, float]) -> dict:
    m = VERSIONS[version]
    log_s = m.bias + sum(m.weights[f] * d[f] for f in FEATURES)
    out = {"log_s": round(log_s, 3), "class": "soluble" if log_s >= -2.0 else "poorly_soluble"}
    if m.sigma:
        out["interval"] = {"low": round(log_s - 1.96 * m.sigma, 3), "high": round(log_s + 1.96 * m.sigma, 3)}
    return out
