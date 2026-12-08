"""One-command offline eval: python -m psrw.evaluation (exit 1 if the gate fails)."""
import json
import sys

from psrw import review, triage
from psrw.review import DATA

SET = json.loads((DATA / "eval_set.json").read_text())
BASELINE = json.loads((DATA / "eval_baseline.json").read_text()) if (DATA / "eval_baseline.json").exists() else {}
ORDER = ["low", "medium", "high", "critical"]


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3)}


def eval_designs() -> dict:
    by_split: dict[str, list[int]] = {}
    by_threat: dict[str, list[int]] = {}
    misses = []
    for d in SET["designs"]:
        got = review.review(d["text"])
        gaps = {f.id for f in got.gaps}
        addr = {f.id for f in got.findings if f.status == "addressed"}
        want_g, want_a = set(d["gaps"]), set(d["addressed"])
        for tid in sorted(gaps | addr | want_g | want_a):
            t = by_threat.setdefault(tid, [0, 0, 0])
            s = by_split.setdefault(d["split"], [0, 0, 0])
            for acc in (t, s):
                acc[0] += tid in gaps and tid in want_g
                acc[1] += tid in gaps and tid not in want_g
                acc[2] += tid not in gaps and tid in want_g
        if gaps != want_g or addr != want_a:
            misses.append({"id": d["id"], "gaps_got": sorted(gaps), "gaps_want": sorted(want_g),
                           "addressed_got": sorted(addr), "addressed_want": sorted(want_a)})
    total = [sum(v[i] for v in by_threat.values()) for i in range(3)]
    return {"overall": _prf(*total), "by_split": {k: _prf(*v) for k, v in sorted(by_split.items())},
            "by_threat": {k: _prf(*v) | {"title": review.BY_ID[k]["title"]} for k, v in sorted(by_threat.items())},
            "misses": misses, "n": len(SET["designs"])}


def eval_reports() -> dict:
    reps = [{k: v for k, v in r.items() if k != "gold"} for r in SET["reports"]]
    got = {r["id"]: r for r in triage.triage(reps)["results"]}
    n = len(reps)
    cls_ok = band_ok = status_ok = claimed_ok = 0
    dup = [0, 0, 0]
    misses = []
    for r in SET["reports"]:
        g, x = r["gold"], got[r["id"]]
        cls_ok += x["cls"] == g["cls"]
        band_ok += x["band"] == g["band"]
        status_ok += x["status"] == g["status"]
        claimed_ok += r["claimed"] == g["band"]
        is_dup, want_dup = x["status"] == "duplicate", g["status"] == "duplicate"
        dup[0] += is_dup and want_dup
        dup[1] += is_dup and not want_dup
        dup[2] += want_dup and not is_dup
        if (x["cls"], x["band"], x["status"]) != (g["cls"], g["band"], g["status"]):
            misses.append({"id": r["id"], "got": [x["cls"], x["band"], x["status"]], "want": [g["cls"], g["band"], g["status"]]})
    return {"n": n, "class_accuracy": round(cls_ok / n, 3), "severity_accuracy": round(band_ok / n, 3),
            "status_accuracy": round(status_ok / n, 3), "reporter_claimed_severity_accuracy": round(claimed_ok / n, 3),
            "duplicates": _prf(*dup), "misses": misses}


def evaluate() -> dict:
    d, r = eval_designs(), eval_reports()
    metrics = {"design_precision": d["overall"]["precision"], "design_recall": d["overall"]["recall"],
               "class_accuracy": r["class_accuracy"], "severity_accuracy": r["severity_accuracy"],
               "status_accuracy": r["status_accuracy"], "duplicate_recall": r["duplicates"]["recall"]}
    failures = [f"{k} {v} < baseline {BASELINE[k]}" for k, v in metrics.items() if k in BASELINE and v < BASELINE[k]]
    return {"designs": d, "reports": r, "metrics": metrics, "baseline": BASELINE,
            "gate": {"pass": not failures, "failures": failures}}


if __name__ == "__main__":
    rep = evaluate()
    d, r = rep["designs"], rep["reports"]
    print(f"Designs ({d['n']}): precision {d['overall']['precision']} recall {d['overall']['recall']}")
    for k, v in d["by_split"].items():
        print(f"  {k}: precision {v['precision']} recall {v['recall']}")
    for m in d["misses"]:
        print("  design miss:", m)
    print(f"Reports ({r['n']}): class {r['class_accuracy']} severity {r['severity_accuracy']} "
          f"(reporter-claimed {r['reporter_claimed_severity_accuracy']}) status {r['status_accuracy']} "
          f"duplicate recall {r['duplicates']['recall']}")
    for m in r["misses"]:
        print("  report miss:", m)
    print("gate:", "PASS" if rep["gate"]["pass"] else "FAIL " + "; ".join(rep["gate"]["failures"]))
    sys.exit(0 if rep["gate"]["pass"] else 1)
