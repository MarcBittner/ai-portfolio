"""Labelled synthetic trajectories, per-class numbers, and the alert-budget gate."""
from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import median

from . import detect
from .sim import trajectory

SECONDS = 3600
CLASSES = {"stable": 24, "hemorrhage": 24, "compensated": 12}
GATE = {"min_recall": 0.9, "max_false_per_hour": 0.25}
STORED = Path(__file__).resolve().parent.parent.parent / "eval" / "stored-report.json"


def _corpus() -> list[tuple[str, list[dict], int | None]]:
    out = []
    for kind, n in CLASSES.items():
        for i in range(n):
            slope = 0.6 + (i % 5) * 0.2
            readings, onset = trajectory(1000 + i, kind, SECONDS, slope=slope)
            out.append((kind, readings, onset))
    return out


def evaluate() -> dict:
    corpus = _corpus()
    hours = len(corpus) * SECONDS / 3600
    report = {"casualties": len(corpus), "casualty_hours": hours, "gate": GATE, "detectors": {}}
    for name in detect.DETECTORS:
        per = {k: {"cases": 0, "detected": 0, "delays": []} for k in ("hemorrhage", "compensated")}
        false_alerts = 0
        for kind, readings, onset in corpus:
            alerts = detect.alerts(readings, name)
            if onset is None:
                false_alerts += len(alerts)
                continue
            false_alerts += sum(1 for a in alerts if a["ts"] < onset)
            hits = [a for a in alerts if a["ts"] >= onset]
            per[kind]["cases"] += 1
            if hits:
                per[kind]["detected"] += 1
                per[kind]["delays"].append(hits[0]["ts"] - onset)
        pos = sum(p["cases"] for p in per.values())
        det = sum(p["detected"] for p in per.values())
        delays = [d for p in per.values() for d in p["delays"]]
        row = {
            "recall": round(det / pos, 3),
            "false_alerts": false_alerts,
            "false_per_hour": round(math.fsum([false_alerts]) / hours, 3),
            "median_delay_s": median(delays) if delays else None,
            "by_class": {k: {"cases": p["cases"], "detected": p["detected"],
                             "recall": round(p["detected"] / p["cases"], 3)} for k, p in per.items()},
        }
        row["passes_gate"] = row["recall"] >= GATE["min_recall"] and row["false_per_hour"] <= GATE["max_false_per_hour"]
        report["detectors"][name] = row
    return report


def stored() -> dict:
    return json.loads(STORED.read_text())


def write_stored() -> None:
    STORED.write_text(json.dumps(evaluate(), indent=2) + "\n")
