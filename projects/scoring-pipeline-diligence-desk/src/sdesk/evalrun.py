"""Seed each defect alone into the same feed and score the review: did it find that class, and only that class?"""
from __future__ import annotations

import json
from pathlib import Path

from . import checks, data, pipeline

GATE = {"min_class_recall": 1.0, "max_false_findings_clean": 0, "min_hardened_corr": 0.85, "min_all_defects_corr": 0.85}
STORED = Path(__file__).resolve().parent.parent.parent / "eval" / "stored-report.json"
SEEDS = (7, 11, 23)


def evaluate() -> dict:
    ref = {s: pipeline.run_hardened(data.clean_reference(s))["scores"] for s in SEEDS}
    clean_false = sum(len(checks.detect(data.clean_reference(s))) for s in SEEDS)
    per = {}
    for d in data.DEFECTS:
        hit = extra = 0
        fcorr, hcorr = [], []
        crashed = 0
        for s in SEEDS:
            rows = data.generate({d}, s)
            found = {f["class"] for f in checks.detect(rows)}
            hit += d in found
            extra += len(found - {d, "crash"})
            f, h = pipeline.run_fragile(rows), pipeline.run_hardened(rows)
            crashed += not f["ok"]
            if f["ok"]:
                fcorr.append(pipeline.spearman(f["scores"], ref[s]))
            hcorr.append(pipeline.spearman(h["scores"], ref[s]))
        per[d] = {"seeds": len(SEEDS), "detected": hit, "other_classes_flagged": extra,
                  "fragile_crashed": crashed,
                  "fragile_corr": round(sum(fcorr) / len(fcorr), 3) if fcorr else None,
                  "hardened_corr": round(sum(hcorr) / len(hcorr), 3)}
    allc = [pipeline.spearman(pipeline.run_hardened(data.generate(set(data.DEFECTS), s))["scores"], ref[s]) for s in SEEDS]
    all_corr = round(sum(allc) / len(allc), 3)
    rep = {"seeds": list(SEEDS), "gate": GATE, "clean_false_findings": clean_false, "by_defect": per,
           "all_defects_hardened_corr": all_corr}
    rep["passes_gate"] = (
        all(p["detected"] / p["seeds"] >= GATE["min_class_recall"] for p in per.values())
        and clean_false <= GATE["max_false_findings_clean"]
        and all(p["hardened_corr"] >= GATE["min_hardened_corr"] for p in per.values())
        and all_corr >= GATE["min_all_defects_corr"]
    )
    return rep


def stored() -> dict:
    return json.loads(STORED.read_text())


def write_stored() -> None:
    STORED.write_text(json.dumps(evaluate(), indent=2) + "\n")
