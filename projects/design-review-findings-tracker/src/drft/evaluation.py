"""One-command offline eval: python -m drft.evaluation (exit 1 if the gate fails)."""
import json
import sys

from drft import review

DESIGNS = json.loads((review.DATA / "designs.json").read_text())
FLOOR = 0.9


def evaluate() -> dict:
    tp = fp = fn = 0
    misses = []
    for d in DESIGNS:
        got = review.review(d["text"])
        gaps = {f["id"] for f in got if f["state"] == "gap"}
        addressed = {f["id"] for f in got if f["state"] == "addressed"}
        want = set(d["gaps"])
        tp += len(gaps & want)
        fp += len(gaps - want)
        fn += len(want - gaps)
        if gaps != want or addressed != set(d["addressed"]):
            misses.append({"id": d["id"], "gaps": sorted(gaps), "want": sorted(want), "addressed": sorted(addressed),
                           "want_addressed": d["addressed"]})
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    return {"designs": len(DESIGNS), "precision": round(precision, 3), "recall": round(recall, 3),
            "misses": misses, "pass": min(precision, recall) >= FLOOR}


if __name__ == "__main__":
    r = evaluate()
    print(json.dumps(r, indent=1))
    sys.exit(0 if r["pass"] else 1)
