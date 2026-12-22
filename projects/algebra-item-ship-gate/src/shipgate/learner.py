"""Discriminative side: logistic regression for P(correct) from synthetic mobile learners,
used to pick the next item and to measure what the mobile signals add."""
from __future__ import annotations

import math
import random
from functools import lru_cache

from .items import DIFFICULTY

SIGNALS = ["response_seconds", "answer_changes", "scroll_backs", "hint_opened"]
BASE = ["ability", "difficulty"]


def simulate(n: int, seed: int, latency_shift: float = 0.0) -> list[dict]:
    """Synthetic events. A hidden 'confusion' state drives both the taps and the outcome."""
    r = random.Random(seed)
    rows = []
    for _ in range(n):
        ability = r.gauss(0, 1)
        difficulty = r.choice(list(DIFFICULTY.values()))
        confusion = r.gauss(0, 1)
        p = 1 / (1 + math.exp(-(1.4 * (ability - difficulty) - 1.3 * confusion + 0.4)))
        rows.append({
            "ability": ability,
            "difficulty": difficulty,
            "response_seconds": max(2.0, 14 + 6 * confusion + 3 * difficulty + r.gauss(0, 3) + latency_shift),
            "answer_changes": max(0, round(0.8 + 0.8 * confusion + r.gauss(0, 0.6))),
            "scroll_backs": max(0, round(0.6 + 0.6 * confusion + r.gauss(0, 0.7))),
            "hint_opened": int(confusion + r.gauss(0, 0.8) > 0.9),
            "correct": int(r.random() < p),
        })
    return rows


def _x(row: dict, feats: list[str]) -> list[float]:
    scale = {"response_seconds": 0.1}
    return [1.0] + [row[f] * scale.get(f, 1.0) for f in feats]


def fit(rows: list[dict], feats: list[str], steps: int = 250, lr: float = 0.3) -> list[float]:
    xs = [_x(row, feats) for row in rows]
    w = [0.0] * len(xs[0])
    for _ in range(steps):
        g = [0.0] * len(w)
        for x, row in zip(xs, rows, strict=True):
            err = 1 / (1 + math.exp(-sum(a * b for a, b in zip(w, x, strict=True)))) - row["correct"]
            for j, v in enumerate(x):
                g[j] += err * v
        w = [a - lr * b / len(xs) for a, b in zip(w, g, strict=True)]
    return w


def predict(w: list[float], row: dict, feats: list[str]) -> float:
    return 1 / (1 + math.exp(-sum(a * b for a, b in zip(w, _x(row, feats), strict=True))))


def auc(scores: list[float], labels: list[int]) -> float:
    ranked = sorted(zip(scores, labels, strict=True))
    pos = sum(labels)
    neg = len(labels) - pos
    rank_sum = sum(i + 1 for i, (_, y) in enumerate(ranked) if y)
    return (rank_sum - pos * (pos + 1) / 2) / (pos * neg)


@lru_cache(maxsize=1)
def models() -> dict:
    train, test = simulate(1500, 1), simulate(1000, 2)
    out = {}
    for name, feats in (("skill_only", BASE), ("with_mobile_signals", BASE + SIGNALS)):
        w = fit(train, feats)
        scores = [predict(w, row, feats) for row in test]
        out[name] = {"w": w, "features": feats, "auc": round(auc(scores, [t["correct"] for t in test]), 3)}
    return out


def recommend(ability: float, signals: dict, target: float = 0.7) -> dict:
    m = models()["with_mobile_signals"]
    options = []
    for skill, difficulty in DIFFICULTY.items():
        p = predict(m["w"], {"ability": ability, "difficulty": difficulty, **signals}, m["features"])
        options.append({"skill": skill, "p_correct": round(p, 3)})
    best = min(options, key=lambda o: abs(o["p_correct"] - target))
    return {"next_skill": best["skill"], "target": target, "options": options}


def psi(expected: list[float], actual: list[float], bins: int = 8) -> float:
    cuts = sorted(expected)
    edges = [cuts[len(cuts) * i // bins] for i in range(1, bins)]

    def shares(values: list[float]) -> list[float]:
        counts = [0] * bins
        for v in values:
            counts[sum(v > e for e in edges)] += 1
        return [max(c / len(values), 1e-4) for c in counts]

    return sum((a - e) * math.log(a / e) for e, a in zip(shares(expected), shares(actual), strict=True))


def drift(latency_shift: float) -> dict:
    ref = [r["response_seconds"] for r in simulate(1500, 1)]
    live = [r["response_seconds"] for r in simulate(600, 7, latency_shift)]
    value = round(psi(ref, live), 3)
    status = "alarm" if value >= 0.25 else "watch" if value >= 0.1 else "stable"
    return {"signal": "response_seconds", "psi": value, "status": status}
