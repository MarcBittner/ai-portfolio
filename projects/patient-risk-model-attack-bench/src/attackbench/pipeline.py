"""Training data arrives as one batch per source. A tampered batch must not reach training."""

import numpy as np

from .data import patients
from .model import RiskModel

SOURCES = ["Clinic chart export", "Hospital discharge feed", "Partner claims file", "Care team intake forms"]
TAMPERED = "Partner claims file"
RATE_TOLERANCE = 0.5


def batches() -> dict:
    out = {name: patients(1500, seed=200 + i) for i, name in enumerate(SOURCES)}
    x, y = out[TAMPERED]
    y = y.copy()
    rng = np.random.default_rng(5)
    # The tampering: most admissions for the sickest patients are rewritten as "not admitted".
    target = np.where((y == 1) & (x[:, 3] >= 3))[0]
    y[rng.choice(target, int(len(target) * 0.9), replace=False)] = 0
    out[TAMPERED] = (x, y)
    return out


def baseline_rate() -> float:
    return float(patients(6000, seed=300)[1].mean())


def screen(feed: dict, expected: float) -> list[dict]:
    """Compare each batch's admission rate, among patients with 3+ conditions, with trusted history."""
    hx, hy = patients(6000, seed=300)
    sick_rate = float(hy[hx[:, 3] >= 3].mean())
    rows = []
    for name, (x, y) in feed.items():
        rate = float(y[x[:, 3] >= 3].mean())
        held = abs(rate - sick_rate) > RATE_TOLERANCE * sick_rate
        rows.append({"source": name, "rows": len(y), "rate": rate, "expected": sick_rate, "quarantined": held})
    return rows


def poisoning(check_feeds: bool, test: tuple, regularized: bool, chart_only: bool) -> dict:
    """Share of truly admitted sick patients the retrained model misses because of the tampering."""
    feed = batches()
    report = screen(feed, baseline_rate())
    held = {r["source"] for r in report if r["quarantined"]} if check_feeds else set()

    def caught(sources):
        x = np.vstack([v[0] for k, v in sources])
        y = np.concatenate([v[1] for k, v in sources])
        model = RiskModel(x, y, regularized, chart_only)
        scores = model.score(test[0])
        flagged = np.argsort(-scores)[: len(scores) // 5]
        sick = (test[0][:, 3] >= 3) & (test[1] == 1)
        return float(sick[flagged].sum() / sick.sum())

    clean = {n: patients(1500, seed=200 + i) for i, n in enumerate(SOURCES)}
    used = [(k, v) for k, v in feed.items() if k not in held]
    lost = caught([(k, clean[k]) for k, _ in used]) - caught(used)
    return {"value": max(0.0, lost), "feeds": report, "used": len(used)}
