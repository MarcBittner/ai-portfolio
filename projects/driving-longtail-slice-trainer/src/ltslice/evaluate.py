from __future__ import annotations

import numpy as np

from .data import SLICES, TAIL, TRAIN_MIX, Scenes
from .model import Net

GATES = {
    "tail_brake_recall_min": 0.85,
    "overall_accuracy_max_drop": 0.02,
    "no_slice_regression": 0.03,
    "world_mae_tail_max_m": 3.5,
}


def per_slice(net: Net, test: Scenes) -> dict:
    pred, gap = net.predict(test.x)
    out = {}
    for si, name in enumerate(SLICES):
        m = test.slice_id == si
        brake = m & (test.action == 2)
        out[name] = {
            "n": int(m.sum()),
            "accuracy": round(float((pred[m] == test.action[m]).mean()), 3),
            "brake_recall": round(float((pred[brake] == 2).mean()), 3) if brake.any() else None,
            "missed_brakes": int((pred[brake] != 2).sum()),
            "world_mae_m": round(float(np.abs(gap[m] - test.gap_2s[m]).mean() * 100), 2),
        }
    out["overall"] = {
        "n": len(test.action),
        "accuracy": round(sum(f * out[s]["accuracy"] for f, s in zip(TRAIN_MIX, SLICES, strict=True)), 3),
    }
    return out


def gate(base: dict, new: dict) -> list[dict]:
    tail = [t for t in TAIL if new[t]["brake_recall"] is not None]
    worst = min(new[t]["brake_recall"] for t in tail)
    drop = base["overall"]["accuracy"] - new["overall"]["accuracy"]
    regress = max(base[s]["accuracy"] - new[s]["accuracy"] for s in SLICES)
    mae = max(new[t]["world_mae_m"] for t in TAIL)
    return [
        {"name": "worst tail slice brake recall", "value": worst, "limit": f">= {GATES['tail_brake_recall_min']}", "pass": worst >= GATES["tail_brake_recall_min"]},
        {"name": "overall accuracy drop", "value": round(drop, 3), "limit": f"<= {GATES['overall_accuracy_max_drop']}", "pass": drop <= GATES["overall_accuracy_max_drop"]},
        {"name": "largest single-slice accuracy drop", "value": round(regress, 3), "limit": f"<= {GATES['no_slice_regression']}", "pass": regress <= GATES["no_slice_regression"]},
        {"name": "worst tail world-head error (m)", "value": mae, "limit": f"<= {GATES['world_mae_tail_max_m']}", "pass": mae <= GATES["world_mae_tail_max_m"]},
    ]
