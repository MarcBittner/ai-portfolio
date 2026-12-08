"""Offline eval of the deterministic core and of the verifier. Reproduces to the digit."""
from __future__ import annotations

from . import verify
from .cases import EVAL_CASES, KNOWN_LIMITS
from .matcher import match_line

CLASSES = ("matched", "ambiguous", "no_match", "refuse")
GATE = {"class_accuracy": 0.95, "sku_accuracy": 1.0, "limits_wrong_sku": 0, "drift_caught": 1.0, "drift_false_alarms": 0.0}

_DRIFT_PROBES = [
    ("Quote total is $41.20 for 2 lines.", False), ("Quote total is $99.99 for 2 lines.", True),
    ("Total $41.20, line 1 is $10.00.", False), ("Total $41.20, line 1 is $12.00.", True),
    ("2 lines quoted, 500 pcs of HHCS-M8x1.25-40-8.8-ZN.", False), ("2 lines quoted, 900 pcs of HHCS-M8x1.25-40-8.8-ZN.", True),
    ("Quoted 1 of 3 lines; total $41.20.", True), ("Total $41.20 (1,000 pcs at $0.0512).", True),
    ("Total $41.20.", False), ("Total $4,120.00.", True),
    ("Ship HHCS-M8x1.25-40-8.8-ZN and HHCS-M8x1.25-99-8.8-ZN.", True), ("Ship HHCS-M8x1.25-40-8.8-ZN.", False),
]


def _drift_probe() -> dict:
    allowed = {"total": 41.20, "line_1": 10.00, "lines": 2, "qty_1": 500, "qty_2": 1000, "unit": 0.0412}
    sku_ids = {"HHCS-M8x1.25-40-8.8-ZN"}
    caught = false_alarm = bad = good = 0
    for text, is_bad in _DRIFT_PROBES:
        r = verify.check_narration(text, sku_ids, allowed)
        bad += is_bad
        good += not is_bad
        flagged = not r["ok"]
        caught += is_bad and flagged
        false_alarm += (not is_bad) and flagged
    return {"bad_probes": bad, "caught": caught, "clean_probes": good, "false_alarms": false_alarm}


def run() -> dict:
    per = {c: {"tp": 0, "fp": 0, "fn": 0} for c in CLASSES}
    sku_ok = sku_n = 0
    misses = []
    for text, exp, sku in EVAL_CASES:
        got = match_line(text)
        for c in CLASSES:
            per[c]["tp"] += exp == c and got["class"] == c
            per[c]["fp"] += exp != c and got["class"] == c
            per[c]["fn"] += exp == c and got["class"] != c
        if exp == "matched":
            sku_n += 1
            sku_ok += got["sku"] == sku
        if got["class"] != exp or (exp == "matched" and got["sku"] != sku):
            misses.append({"text": text, "expected": exp, "expected_sku": sku, "got": got["class"], "got_sku": got["sku"]})
    rows = []
    for c in CLASSES:
        t = per[c]
        n = t["tp"] + t["fn"]
        rows.append({"class": c, "cases": n, "precision": round(t["tp"] / (t["tp"] + t["fp"]), 3) if t["tp"] + t["fp"] else None,
                     "recall": round(t["tp"] / n, 3) if n else None})
    acc = round(sum(t["tp"] for t in per.values()) / len(EVAL_CASES), 3)
    lim_wrong = lim_review = 0
    for text, truth in KNOWN_LIMITS:
        got = match_line(text)
        lim_wrong += got["sku"] not in (None, truth)
        lim_review += got["sku"] is None
    limits = {"cases": len(KNOWN_LIMITS), "sent_to_review": lim_review, "wrong_sku": lim_wrong}
    drift = _drift_probe()
    metrics = {"class_accuracy": acc, "sku_accuracy": round(sku_ok / sku_n, 3),
               "drift_caught": round(drift["caught"] / drift["bad_probes"], 3),
               "drift_false_alarms": round(drift["false_alarms"] / drift["clean_probes"], 3),
               "limits_wrong_sku": lim_wrong}
    passed = (metrics["class_accuracy"] >= GATE["class_accuracy"] and metrics["sku_accuracy"] >= GATE["sku_accuracy"]
              and metrics["drift_caught"] >= GATE["drift_caught"] and metrics["drift_false_alarms"] <= GATE["drift_false_alarms"]
              and lim_wrong <= GATE["limits_wrong_sku"])
    return {"cases": len(EVAL_CASES), "per_class": rows, "metrics": metrics, "gate": GATE, "passed": passed,
            "drift": drift, "limits": limits, "misses": misses}


if __name__ == "__main__":
    import json
    r = run()
    print(json.dumps(r, indent=2))
    raise SystemExit(0 if r["passed"] else 1)
