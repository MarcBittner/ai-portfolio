"""Offline eval of the rules path: per-field precision and recall, with a regression gate."""
from __future__ import annotations

import json
import sys

from .data import GOLD, HOLDOUT, SUBMISSIONS
from .extract import LABELS, merge, rules_extract

# Floors on what the offline rules score today. Precision matters most: a wrong auto-accepted value reaches a quote.
GATE = {"min_precision": 1.0, "min_recall": 0.85}


def evaluate() -> dict:
    cases = [(SUBMISSIONS[k]["text"], GOLD[k]) for k in GOLD] + list(HOLDOUT.values())
    per = {f: {"tp": 0, "fp": 0, "fn": 0, "abstain_ok": 0} for f in LABELS}
    misses = []
    for text, gold in cases:
        for row in merge(rules_extract(text), {}):
            f, want = row["field"], gold.get(row["field"])
            got = "CONFLICT" if row["status"] == "conflict" else row["value"]
            if want is None:
                per[f]["abstain_ok" if got is None else "fp"] += 1
            elif got == want:
                per[f]["tp"] += 1
            else:
                per[f]["fn" if got is None else "fp"] += 1
                misses.append({"field": f, "expected": want, "got": got, "doc": text[:90]})
    table = []
    for f, c in per.items():
        present = c["tp"] + c["fn"]
        table.append({"field": LABELS[f], "present": present, "correct": c["tp"], "wrong": c["fp"], "missed": c["fn"], "correctly_blank": c["abstain_ok"]})
    tp = sum(c["tp"] for c in per.values())
    fp = sum(c["fp"] for c in per.values())
    expected = sum(len(g) for _, g in cases)
    precision, recall = tp / (tp + fp) if tp + fp else 0.0, tp / expected
    return {"documents": len(cases), "table": table, "misses": misses, "precision": round(precision, 3), "recall": round(recall, 3), "gate": GATE,
            "passed": precision >= GATE["min_precision"] and recall >= GATE["min_recall"]}


if __name__ == "__main__":
    report = evaluate()
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["passed"] else 1)
