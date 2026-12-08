"""Output-quality eval against the labelled set: per-class precision/recall, guardrails on vs off, per chaos profile."""

from __future__ import annotations

import sys
from typing import Any

from . import pipeline as pl
from .corpus import DOCS, LABELS

GATE = {"hot_recall": 0.95, "accuracy": 0.88, "ungrounded_accepted": 0}


def score(docs=DOCS, chaos: str = "flaky", guard: bool = True) -> dict[str, Any]:
    job, cache = pl.Job("eval"), pl.Cache()
    pl.run(job, docs, cache, chaos=chaos, guard=guard)
    pred = {r["doc_id"]: r for r in job.store.values()}
    per, correct, scored, ungrounded = {}, 0, 0, 0
    for lab in LABELS:
        tp = sum(1 for d in docs if d.label == lab and pred.get(d.id, {}).get("label") == lab)
        fn = sum(1 for d in docs if d.label == lab and d.id in pred and pred[d.id]["label"] != lab) + sum(
            1 for d in docs if d.label == lab and d.id not in pred)
        fp = sum(1 for d in docs if d.label != lab and pred.get(d.id, {}).get("label") == lab)
        per[lab] = {"precision": round(tp / (tp + fp), 3) if tp + fp else None,
                    "recall": round(tp / (tp + fn), 3) if tp + fn else None, "n": tp + fn}
    for d in docs:
        p = pred.get(d.id)
        if p is None:
            continue
        scored += 1
        correct += p["label"] == d.label
        q = " ".join(p["quote"].split()).lower()
        if p["label"] != "not_responsive" and q not in " ".join(d.text.split()).lower():
            ungrounded += 1
    return {"chaos": chaos, "guardrails": guard, "accuracy": round(correct / scored, 3) if scored else 0.0,
            "committed": scored, "dead_letters": len(job.dead), "ungrounded_accepted": ungrounded,
            "per_class": per, "calls": job.stats.provider_calls, "cost_units": round(job.stats.cost, 1)}


def run() -> dict[str, Any]:
    rows = [score(chaos=c, guard=g) for c in ("calm", "flaky", "outage") for g in (True, False)]
    flaky = next(r for r in rows if r["chaos"] == "flaky" and r["guardrails"])
    checks = {
        "accuracy": flaky["accuracy"] >= GATE["accuracy"],
        "hot_recall": (flaky["per_class"]["hot"]["recall"] or 0) >= GATE["hot_recall"],
        "ungrounded_accepted": flaky["ungrounded_accepted"] <= GATE["ungrounded_accepted"],
    }
    return {"rows": rows, "gate": GATE, "checks": checks, "passed": all(checks.values()),
            "note": "Simulated providers with seeded faults; measures the pipeline, not a model."}


if __name__ == "__main__":
    out = run()
    for r in out["rows"]:
        print(f'{r["chaos"]:7} guardrails={"on " if r["guardrails"] else "off"} acc={r["accuracy"]} '
              f'hot_recall={r["per_class"]["hot"]["recall"]} dead={r["dead_letters"]} ungrounded={r["ungrounded_accepted"]}')
    print("GATE", "PASS" if out["passed"] else "FAIL", out["checks"])
    sys.exit(0 if out["passed"] else 1)
