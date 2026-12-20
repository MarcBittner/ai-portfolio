"""Scores the agent against the labelled alerts and shows what each review threshold trades away."""

from __future__ import annotations

from . import agent, data

THRESHOLDS = [0.2, 0.4, 0.5, 0.6, 0.8, 1.0]


def run_all() -> list[dict]:
    return [{**agent.investigate(a), "label": a["label"], "archetype": a["archetype"], "title": a["title"]} for a in data.ALERTS]


def at(threshold: float, results: list[dict] | None = None) -> dict:
    results = results or run_all()
    auto = [r for r in results if agent.decide(r, threshold) == "auto"]
    wrong = [r for r in auto if r["verdict"] != r["label"]]
    missed = [r for r in wrong if r["label"] == "malicious"]
    return {
        "threshold": threshold, "alerts": len(results), "auto": len(auto), "human_review": len(results) - len(auto),
        "auto_rate": round(len(auto) / len(results), 3), "auto_accuracy": round(1 - len(wrong) / len(auto), 3) if auto else None,
        "wrong_auto": len(wrong), "missed_threats": len(missed), "missed_titles": sorted({r["title"] for r in missed}),
    }


def sweep() -> list[dict]:
    results = run_all()
    return [at(t, results) for t in THRESHOLDS]
