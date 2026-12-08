"""Pilot validation: score the model's findings against the customer's reviewer labels,
sweep the confidence threshold, and pick the operating point the customer's targets allow."""

from __future__ import annotations

from pilotdesk.data import CLASSES

THRESHOLDS = [round(0.30 + 0.05 * i, 2) for i in range(14)]
READY, TUNE, OUT = "ready", "needs tuning on more of the customer's imagery", "out of reach for this pilot"


def score(cleaned: dict, truth: dict, threshold: float) -> dict:
    flagged = {(d["image_id"], d["cls"]) for d in cleaned["detections"] if d["conf"] >= threshold}
    labels = {(i, c) for i, c in truth.items() if c and i in cleaned["images"]}
    per = {}
    for cls in CLASSES:
        tp = len({f for f in flagged if f[1] == cls} & labels)
        fp = len({f for f in flagged if f[1] == cls} - labels)
        fn = len({u for u in labels if u[1] == cls} - flagged)
        per[cls] = {"tp": tp, "fp": fp, "fn": fn, **_pr(tp, fp, fn)}
    tp, fp, fn = (sum(p[k] for p in per.values()) for k in ("tp", "fp", "fn"))
    return {"threshold": threshold, "per_class": per, "flagged": len(flagged), "images": len(cleaned["images"]),
            **_pr(tp, fp, fn), "tp": tp, "fp": fp, "fn": fn}


def _pr(tp: int, fp: int, fn: int) -> dict:
    return {"precision": round(tp / (tp + fp), 3) if tp + fp else None,
            "recall": round(tp / (tp + fn), 3) if tp + fn else None}


def sweep(cleaned: dict, truth: dict) -> list[dict]:
    return [score(cleaned, truth, t) for t in THRESHOLDS]


def pick(rows: list[dict], min_precision: float) -> dict:
    ok = [r for r in rows if r["precision"] is not None and r["precision"] >= min_precision]
    return max(ok, key=lambda r: (r["recall"], r["threshold"])) if ok else rows[-1]


def verdicts(row: dict, target_recall: float, min_precision: float) -> dict:
    out = {}
    for cls, p in row["per_class"].items():
        if p["recall"] is None:
            out[cls] = "no labelled examples"
        elif p["recall"] >= target_recall and (p["precision"] or 0) >= min_precision:
            out[cls] = READY
        elif p["recall"] < target_recall * 0.7:
            out[cls] = OUT
        else:
            out[cls] = TUNE
    return out
