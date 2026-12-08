"""Offline eval: the diagnoser and the READY gate over injected defects on every prospect."""

from __future__ import annotations

from vsbench.agent import recommend
from vsbench.bench import BASELINE, benchmark
from vsbench.corpus import DEFECTS, build, inject, sample_ids
from vsbench.health import apply_fix, diagnose

_CACHE: dict | None = None


def run() -> dict:
    global _CACHE
    if _CACHE:
        return _CACHE
    cases = []
    for pid in sample_ids():
        base = build(pid)
        for defect in DEFECTS:
            p = inject(base, defect)
            codes = sorted(f["code"] for f in diagnose(p))
            expected = [] if defect == "none" else [defect]
            status = "NOT READY" if codes else recommend(p)["status"]
            cases.append({"prospect": pid, "defect": defect, "found": codes,
                          "correct": codes == expected, "status": status})
    classes = []
    for c in DEFECTS[1:]:
        tp = sum(1 for x in cases if x["defect"] == c and c in x["found"])
        fn = sum(1 for x in cases if x["defect"] == c and c not in x["found"])
        fp = sum(1 for x in cases if x["defect"] != c and c in x["found"])
        classes.append({"class": c, "cases": tp + fn, "recall": round(tp / max(1, tp + fn), 3),
                        "precision": round(tp / max(1, tp + fp), 3), "false_alarms": fp})
    clean = [x for x in cases if x["defect"] == "none"]
    bad = [x for x in cases if x["defect"] != "none"]

    drift = inject(build("retail-catalog"), "metadata_drift")
    hit_before = next(r for r in benchmark(drift)["designs"] if r["id"] == BASELINE)["hit5"]
    fixed = apply_fix(drift, "metadata_drift")
    hit_after = next(r for r in benchmark(fixed)["designs"] if r["id"] == BASELINE)["hit5"]
    exact = [r["ann_recall"] for pid in sample_ids()
             for r in benchmark(build(pid))["designs"] if r["id"] == BASELINE]

    gates = [
        {"gate": "No defective corpus is marked READY",
         "pass": all(x["status"] != "READY" for x in bad), "detail": f"{len(bad)} defective cases"},
        {"gate": "Every clean corpus reaches READY",
         "pass": all(x["status"] == "READY" for x in clean), "detail": f"{len(clean)} clean cases"},
        {"gate": "Diagnosis exactly matches the injected defect (no extras)",
         "pass": all(x["correct"] for x in cases), "detail": f"{sum(x['correct'] for x in cases)}/{len(cases)}"},
        {"gate": "Metadata fix lifts baseline hit@5 by at least 0.2",
         "pass": hit_after - hit_before >= 0.2, "detail": f"{hit_before} -> {hit_after}"},
        {"gate": "Exact baseline scores recall 1.0 against itself",
         "pass": all(v == 1.0 for v in exact), "detail": f"{len(exact)} prospects"},
    ]
    _CACHE = {"cases": cases, "classes": classes, "gates": gates,
              "passed": all(g["pass"] for g in gates),
              "note": "Defects are injected by this repo's own generator, so this measures the "
                      "detector and the READY gate, not how often real corpora have these defects."}
    return _CACHE
