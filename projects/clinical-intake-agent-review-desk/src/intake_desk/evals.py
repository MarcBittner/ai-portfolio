"""Offline evaluation of agent versions against clinician labels, with a promotion gate."""
from __future__ import annotations

import hashlib
import json

from .agent import PRODUCTION, VERSIONS, triage
from .data import CASES
from .tools import rank

OVER_TRIAGE_CAP = 0.35
ACCURACY_DROP_CAP = 0.02


def score_version(version: str, cases: list[dict] | None = None) -> dict:
    cases = cases if cases is not None else CASES
    rows = []
    for c in cases:
        pred = triage(c["message"], c["meds"], c["age"], version)["disposition"]
        d = rank(pred) - rank(c["label"])
        rows.append({"id": c["id"], "slice": c["slice"], "label": c["label"], "predicted": pred,
                     "outcome": "correct" if d == 0 else "under" if d < 0 else "over"})
    slices: dict[str, dict] = {}
    for r in rows:
        s = slices.setdefault(r["slice"], {"n": 0, "correct": 0, "under": 0, "over": 0})
        s["n"] += 1
        s[r["outcome"]] += 1
    n = len(rows)
    total = {k: sum(r["outcome"] == k for r in rows) for k in ("correct", "under", "over")}
    return {"version": version, "n": n, "accuracy": round(total["correct"] / n, 3),
            "under_triage": total["under"], "over_triage_rate": round(total["over"] / n, 3),
            "slices": slices, "rows": rows}


def gate(candidate: str, production: str = PRODUCTION, cases: list[dict] | None = None) -> dict:
    cand, prod = score_version(candidate, cases), score_version(production, cases)
    reasons = []
    rf = cand["slices"].get("red_flag")
    if rf and rf["under"]:
        missed = [r["id"] for r in cand["rows"] if r["slice"] == "red_flag" and r["outcome"] == "under"]
        reasons.append(f"red_flag slice: {rf['under']} of {rf['n']} dangerous cases under-triaged ({', '.join(missed)})")
    if cand["under_triage"] > prod["under_triage"]:
        reasons.append(f"under-triage rose from {prod['under_triage']} to {cand['under_triage']}")
    if cand["over_triage_rate"] > OVER_TRIAGE_CAP:
        reasons.append(f"over-triage {cand['over_triage_rate']:.0%} exceeds the {OVER_TRIAGE_CAP:.0%} clinician-workload cap")
    if cand["accuracy"] < prod["accuracy"] - ACCURACY_DROP_CAP:
        reasons.append(f"accuracy fell from {prod['accuracy']:.0%} to {cand['accuracy']:.0%}")
    return {"candidate": cand, "production": prod, "passed": not reasons, "reasons": reasons}


def report(cases: list[dict] | None = None) -> dict:
    versions = [score_version(v, cases) for v in VERSIONS]
    body = [{k: v[k] for k in ("version", "accuracy", "under_triage", "over_triage_rate", "slices")} for v in versions]
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
    return {"production": PRODUCTION, "versions": versions, "digest": digest}
