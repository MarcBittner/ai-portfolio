"""Score both engines against the seeded ground truth."""

from . import baseline, lineage
from .data import CASES


def _prf(rows: list[dict], key: str) -> dict:
    tp = sum(1 for r in rows if r["risky"] and r[key] != "allow")
    fp = sum(1 for r in rows if not r["risky"] and r[key] != "allow")
    fn = sum(1 for r in rows if r["risky"] and r[key] == "allow")
    exact = sum(1 for r in rows if r[key] == r["expected"])
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
        "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0,
        "decision_accuracy": round(exact / len(rows), 3),
        "exact": exact,
    }


def run() -> dict:
    rows = []
    skipped = []
    for c in CASES:
        lin = lineage.evaluate(c)
        if lin["decision"] == "out_of_scope":
            skipped.append({"id": c["id"], "title": c["title"],
                            "device_group": c["device_group"]})
            continue
        rows.append({
            "id": c["id"], "title": c["title"], "risky": c["truth"]["risky"],
            "expected": c["truth"]["expected"], "lineage": lin["decision"],
            "baseline": baseline.evaluate(c)["decision"], "note": c["note"],
        })
    return {
        "cases": len(rows),
        "risky": sum(1 for r in rows if r["risky"]),
        "look_alikes": sum(1 for r in rows if not r["risky"]),
        "lineage": _prf(rows, "lineage"),
        "baseline": _prf(rows, "baseline"),
        "rows": rows,
        "out_of_scope": skipped,
    }
