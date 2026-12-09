"""Offline eval: open-threat detection against labelled designs. `python -m itma.evaluation` exits 1 below the gate."""
import json
import sys

from itma.model import DATA, threat_model

DESIGNS: list[dict] = json.loads((DATA / "designs.json").read_text())
FLOOR = {"dev_precision": 0.9, "dev_recall": 0.9}


def evaluate() -> dict:
    rows, totals = [], {}
    for d in DESIGNS:
        found = {i["id"] for i in threat_model(d["text"]) if i["status"] == "open"}
        gold = set(d["gold_gaps"])
        rows.append({"title": d["title"], "split": d["split"], "expected": len(gold), "found": len(found & gold),
                     "missed": sorted(gold - found), "extra": sorted(found - gold)})
        t = totals.setdefault(d["split"], [0, 0, 0])
        t[0] += len(found & gold)
        t[1] += len(found - gold)
        t[2] += len(gold - found)
    metrics = {}
    for split, (tp, fp, fn) in totals.items():
        metrics[f"{split}_precision"] = round(tp / (tp + fp), 3) if tp + fp else 1.0
        metrics[f"{split}_recall"] = round(tp / (tp + fn), 3) if tp + fn else 1.0
    return {"metrics": metrics, "floor": FLOOR, "pass": all(metrics[k] >= v for k, v in FLOOR.items()), "designs": rows}


if __name__ == "__main__":
    result = evaluate()
    print(json.dumps(result, indent=1))
    sys.exit(0 if result["pass"] else 1)
