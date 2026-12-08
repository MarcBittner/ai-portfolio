"""Offline eval against the gold labels: per event class, entity resolution (incl. abstention), extraction, severity, duplicates,
span read-back and note grounding. Exit 1 if a gate fails."""

from __future__ import annotations

import sys

from . import llm
from .data import GOLD, GROUND_EVAL, ITEMS
from .pipeline import EVENTS, run

GATES = {"event_accuracy": 0.85, "severity_accuracy": 0.85, "entity_correct": 0.95, "abstain_correct": 1.0, "field_recall": 0.9,
         "field_precision": 1.0, "span_readback": 1.0, "duplicates": 1.0, "grounding": 1.0}
FIELD = {"phase": "phase", "n": "n", "p": "p_value", "drug": "drug", "outcome": "outcome"}


def _items() -> list[dict]:
    return [dict(zip(("id", "kind", "source", "published", "text"), t, strict=True)) for t in ITEMS]


def run_eval() -> dict:
    recs = run(_items())
    per = {ev: {"n": 0, "right": 0, "predicted": 0} for ev in EVENTS}
    sev = ent = abstain_n = abstain_ok = dup = 0
    want_f = got_f = right_f = spans_n = spans_ok = 0
    for rid, (g_ent, g_ev, g_sev, g_dup, g_fields) in GOLD.items():
        r = recs[rid]
        per[g_ev]["n"] += 1
        per[g_ev]["right"] += r["event"] == g_ev
        per[r["event"]]["predicted"] += 1
        sev += r["severity"] == g_sev
        ent += r["entity"] == g_ent
        if g_ent is None:
            abstain_n += 1
            abstain_ok += r["entity"] is None
        dup += r["duplicate_of"] == g_dup
        found = {f["field"]: f["value"] for f in r["extractions"]}
        for k, v in g_fields.items():
            want_f += 1
            right_f += found.get(FIELD[k]) == v
        got_f += sum(1 for k in FIELD.values() if k in found)
        for f in r["extractions"]:
            spans_n += 1
            spans_ok += bool(r["text"][f["start"]:f["end"]])
    n = len(GOLD)
    grounding = sum(llm.grounded(r, s) == ok for r, s, ok in GROUND_EVAL) / len(GROUND_EVAL)
    metrics = {"event_accuracy": round(sum(p["right"] for p in per.values()) / n, 3), "severity_accuracy": round(sev / n, 3),
               "entity_correct": round(ent / n, 3), "abstain_correct": round(abstain_ok / abstain_n, 3),
               "field_recall": round(right_f / want_f, 3), "field_precision": round(right_f / got_f, 3),
               "span_readback": round(spans_ok / spans_n, 3), "duplicates": round(dup / n, 3), "grounding": round(grounding, 3)}
    classes = {ev: {"n": c["n"], "recall": round(c["right"] / c["n"], 2) if c["n"] else None,
                    "precision": round(c["right"] / c["predicted"], 2) if c["predicted"] else None} for ev, c in per.items()}
    return {"metrics": metrics, "gates": GATES, "gate": all(metrics[k] >= v for k, v in GATES.items()), "classes": classes,
            "sizes": {"items": n, "grounding": len(GROUND_EVAL), "abstain_cases": abstain_n}}


if __name__ == "__main__":
    out = run_eval()
    print(out["metrics"], "PASS" if out["gate"] else "FAIL")
    sys.exit(0 if out["gate"] else 1)
