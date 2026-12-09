"""Seeded logistic regression, model registry with lineage, and the release gate."""

from __future__ import annotations

import hashlib
import json
import math

from . import features

GATES = {"min_replay_auc": 0.80, "max_offline_gap": 0.03, "max_brier": 0.19}


def _x(values: dict, names) -> list[float]:
    spec = {f.name: f for f in features.SCHEMA}
    return [1.0] + [(values.get(n, spec[n].low) - spec[n].low) / (spec[n].high - spec[n].low)
                    for n in names]


def predict(weights: list[float], names, values: dict) -> float:
    z = math.fsum(w * v for w, v in zip(weights, _x(values, names), strict=True))
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def train(rows: list[dict], names, lr: float = 1.5, epochs: int = 220, l2: float = 1e-3):
    xs = [_x(r["values"], names) for r in rows]
    w = [0.0] * len(xs[0])
    for _ in range(epochs):
        g = [0.0] * len(w)
        for x, r in zip(xs, rows, strict=True):
            z = sum(a * b for a, b in zip(w, x, strict=True))
            err = 1 / (1 + math.exp(-max(-30.0, min(30.0, z)))) - r["y"]
            for j, v in enumerate(x):
                g[j] += err * v
        w = [a - lr * (gj / len(rows) + l2 * a) for a, gj in zip(w, g, strict=True)]
    return w


def auc(scores: list[float], labels: list[int]) -> float:
    ranked = sorted(zip(scores, labels, strict=True))
    pos = sum(labels)
    neg = len(labels) - pos
    if not pos or not neg:
        return 0.5
    rank_sum, i = 0.0, 0
    while i < len(ranked):
        j = i
        while j < len(ranked) and ranked[j][0] == ranked[i][0]:
            j += 1
        rank_sum += (i + j + 1) / 2 * sum(y for _, y in ranked[i:j])
        i = j
    return (rank_sum - pos * (pos + 1) / 2) / (pos * neg)


def score_metrics(weights, names, rows):
    p = [predict(weights, names, r["values"]) for r in rows]
    y = [r["y"] for r in rows]
    return {"auc": round(auc(p, y), 3),
            "brier": round(math.fsum((a - b) ** 2 for a, b in zip(p, y, strict=True)) / len(y), 3)}


def digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:12]


def release(version: str, note: str, events, train_ex, test_ex, names,
            point_in_time: bool = True) -> dict:
    """Train, evaluate the way the author would, then replay the way serving would."""
    tr = features.join(events, train_ex, point_in_time)
    own = features.join(events, test_ex, point_in_time)
    served = features.join(events, test_ex, True)
    w = train(tr, names)
    offline = score_metrics(w, names, own)
    replay = score_metrics(w, names, served)
    gap = round(offline["auc"] - replay["auc"], 3)
    gates = [
        {"gate": "replay AUC (point-in-time)", "value": replay["auc"],
         "limit": f">= {GATES['min_replay_auc']}", "ok": replay["auc"] >= GATES["min_replay_auc"]},
        {"gate": "offline minus replay AUC (train/serve skew)", "value": gap,
         "limit": f"<= {GATES['max_offline_gap']}", "ok": gap <= GATES["max_offline_gap"]},
        {"gate": "replay Brier (calibration)", "value": replay["brier"],
         "limit": f"<= {GATES['max_brier']}", "ok": replay["brier"] <= GATES["max_brier"]},
    ]
    data_hash = digest([[r["path"], r["values"], r["y"]] for r in tr])
    params = {"lr": 1.5, "epochs": 220, "l2": 0.001}
    return {
        "version": version, "note": note, "features": list(names), "weights": w,
        "join": "point-in-time" if point_in_time else "latest value",
        "data_hash": data_hash, "params": params,
        "artifact": digest([w, list(names), data_hash, params]),
        "offline": offline, "replay": replay, "gates": gates,
        "passed": all(g["ok"] for g in gates),
    }
