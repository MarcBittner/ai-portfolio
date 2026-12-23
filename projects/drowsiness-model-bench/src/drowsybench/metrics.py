import numpy as np


def auc(y: np.ndarray, score: np.ndarray) -> float:
    pos, neg = score[y == 1], np.sort(score[y == 0])
    if not len(pos) or not len(neg):
        return float("nan")
    below = np.searchsorted(neg, pos, side="left")
    ties = np.searchsorted(neg, pos, side="right") - below
    return float((below + ties / 2).sum() / (len(pos) * len(neg)))


def summary(y: np.ndarray, prob: np.ndarray) -> dict:
    hit = prob >= 0.5
    return {
        "windows": int(len(y)),
        "auc": round(auc(y, prob), 3),
        "accuracy": round(float((hit == y).mean()), 3),
        "missed_drowsy": round(float((~hit[y == 1]).mean()), 3),
        "false_alarm": round(float(hit[y == 0].mean()), 3),
    }
