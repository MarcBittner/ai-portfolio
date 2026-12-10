"""Per-class and per-condition detector quality against ground truth, with a regression gate."""

from __future__ import annotations

import json
import sys
from functools import lru_cache

from . import dataset
from .models import REGISTRY

DETECTORS = ("detector-small", "detector-large")
IOU_MIN = 0.4
GATE = {"day_recall": 0.95, "night_recall_large": 0.9, "precision": 0.9}


def iou(a: list[int], b: list[int]) -> float:
    x = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    y = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    inter = x * y
    return inter / (a[2] * a[3] + b[2] * b[3] - inter) if inter else 0.0


def score(frame_ids, model_name: str) -> dict:
    tally: dict[str, list[int]] = {}
    for i in frame_ids:
        frame = dataset.sample(i)
        if frame.pixels is None:
            continue
        preds = REGISTRY[model_name].predict(frame)["detections"]
        used: set[int] = set()
        for box in frame.truth:
            hit = next(
                (
                    n
                    for n, p in enumerate(preds)
                    if n not in used and p["label"] == box.label and iou(p["box"], [box.x, box.y, box.w, box.h]) >= IOU_MIN
                ),
                None,
            )
            for group in (box.label, frame.condition, "all"):
                row = tally.setdefault(group, [0, 0, 0])
                row[1] += 1
                if hit is not None:
                    row[0] += 1
            if hit is not None:
                used.add(hit)
        for n, p in enumerate(preds):
            if n not in used:
                for group in (p["label"], frame.condition, "all"):
                    tally.setdefault(group, [0, 0, 0])[2] += 1
    out = {}
    for group, (tp, total, fp) in tally.items():
        out[group] = {
            "objects": total,
            "recall": round(tp / total, 3) if total else 0.0,
            "precision": round(tp / (tp + fp), 3) if tp + fp else 0.0,
        }
    return out


@lru_cache(maxsize=1)
def evaluate() -> dict:
    table = {m: score(range(dataset.SIZE), m) for m in DETECTORS}
    checks = {
        "day recall, both detectors": all(table[m]["day"]["recall"] >= GATE["day_recall"] for m in DETECTORS),
        "night recall, large detector": table["detector-large"]["night"]["recall"] >= GATE["night_recall_large"],
        "precision, large detector": table["detector-large"]["all"]["precision"] >= GATE["precision"],
    }
    return {"table": table, "checks": checks, "passed": all(checks.values())}


if __name__ == "__main__":
    result = evaluate()
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["passed"] else 1)
