"""Evaluation harness: one function turns any (probabilities, labels, slice tags) into the same report, and the same
release gates are applied to every candidate."""

from __future__ import annotations

import numpy as np

GATES = {"macro_f1": 0.90, "scanned_macro_f1": 0.85, "ece": 0.10, "beats_baseline_by": 0.02}


def macro_f1(y: np.ndarray, p: np.ndarray, k: int) -> tuple[float, list[float]]:
    f = []
    for c in range(k):
        tp = float(((p == c) & (y == c)).sum())
        fp = float(((p == c) & (y != c)).sum())
        fn = float(((p != c) & (y == c)).sum())
        f.append(0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
    return sum(f) / k, f


def ece(conf: np.ndarray, correct: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0, 1, bins + 1)
    tot = 0.0
    for lo, hi in zip(edges[:-1], edges[1:], strict=True):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            tot += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(tot)


def evaluate(proba: np.ndarray, y: np.ndarray, scanned: np.ndarray, classes: list[str]) -> dict:
    k = len(classes)
    pred = proba.argmax(1)
    conf = proba.max(1)
    ok = pred == y
    mf, per = macro_f1(y, pred, k)
    sm = scanned.astype(bool)
    return {
        "accuracy": float(ok.mean()),
        "macro_f1": mf,
        "clean_macro_f1": macro_f1(y[~sm], pred[~sm], k)[0],
        "scanned_macro_f1": macro_f1(y[sm], pred[sm], k)[0],
        "ece": ece(conf, ok.astype(float)),
        "per_class_f1": {c: round(v, 3) for c, v in zip(classes, per, strict=True)},
        "worst_class": classes[int(np.argmin(per))],
    }


def routing_curve(proba: np.ndarray, y: np.ndarray, steps: int = 20) -> list[dict]:
    """Confidence threshold -> share auto-accepted and accuracy on that share; the rest goes to a human reviewer."""
    conf, ok = proba.max(1), proba.argmax(1) == y
    out = []
    for t in np.linspace(0.3, 0.99, steps):
        m = conf >= t
        out.append(
            {
                "threshold": round(float(t), 3),
                "coverage": float(m.mean()),
                "accuracy": float(ok[m].mean()) if m.any() else 1.0,
            }
        )
    return out


def pick_threshold(curve: list[dict], target: float) -> dict:
    good = [c for c in curve if c["accuracy"] >= target]
    return max(good, key=lambda c: c["coverage"]) if good else curve[-1]


def gate(report: dict, baseline_f1: float, previous_f1: float | None, gates: dict = GATES) -> list[dict]:
    rows = [
        ("macro_f1", report["macro_f1"] >= gates["macro_f1"], f"{report['macro_f1']:.3f} >= {gates['macro_f1']}"),
        (
            "scanned_macro_f1",
            report["scanned_macro_f1"] >= gates["scanned_macro_f1"],
            f"{report['scanned_macro_f1']:.3f} >= {gates['scanned_macro_f1']}",
        ),
        ("ece", report["ece"] <= gates["ece"], f"{report['ece']:.3f} <= {gates['ece']}"),
        (
            "beats_baseline",
            report["macro_f1"] - baseline_f1 >= gates["beats_baseline_by"],
            f"{report['macro_f1'] - baseline_f1:+.3f} vs rules, need +{gates['beats_baseline_by']}",
        ),
    ]
    if previous_f1 is not None:
        rows.append(
            (
                "no_regression",
                report["macro_f1"] >= previous_f1 - 0.01,
                f"{report['macro_f1']:.3f} vs previous champion {previous_f1:.3f}, allowed drop 0.01",
            )
        )
    return [{"gate": g, "pass": bool(p), "detail": d} for g, p, d in rows]


def recommend(rows: list[dict]) -> dict:
    """Cheapest candidate within 0.01 macro-F1 of the best one that passes every gate; else the best overall."""
    ok = [r for r in rows if r["kind"] == "learned" and all(g["pass"] for g in r["gates"])]
    pool = ok or [r for r in rows if r["kind"] == "learned"]
    best = max(r["report"]["macro_f1"] for r in pool)
    near = [r for r in pool if r["report"]["macro_f1"] >= best - 0.01]
    pick = min(near, key=lambda r: (r["params"], -r["report"]["macro_f1"]))
    why = (
        f"{pick['name']} is within 0.01 macro-F1 of the best passing candidate ({best:.3f}) and the smallest "
        f"({pick['params']:,} parameters, {pick['ms_per_doc']:.3f} ms/doc)."
        if ok
        else f"No candidate passes every gate; {pick['name']} is the best of the learned models ({best:.3f}). "
        "Collect more labelled documents before release."
    )
    return {"name": pick["name"], "passes_all_gates": bool(ok), "why": why}


def model_card(row: dict, n_labels: int, n_test: int) -> dict:
    return {
        "model": row["name"],
        "intended_use": "route a lending document to one of 8 types; low confidence goes to a human",
        "training": {"labelled_documents": n_labels, "starts_from": row["start"]},
        "evaluation": {
            "test_documents": n_test,
            "scanned_share": 0.5,
            **{k: round(v, 3) for k, v in row["report"].items() if isinstance(v, float)},
        },
        "limits": [
            f"weakest type: {row['report']['worst_class']}",
            "trained on synthetic text, not scans of real files",
            "scan noise is character substitution only",
        ],
        "gates": row["gates"],
        "reproducible": {"seeded": True, "features": "hashed uni+bigrams, 2048 dims"},
    }
