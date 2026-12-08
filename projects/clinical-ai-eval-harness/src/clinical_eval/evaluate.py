"""One evaluation run: de-cue, predict, grade, aggregate, cluster failures, apply the gate."""

import time
from collections import Counter

from clinical_eval.candidates import BASELINE, CANDIDATES, predict
from clinical_eval.data import LABELS, Case
from clinical_eval.decue import decue_parts
from clinical_eval.graders import GraderNotCalibrated, calibrate, judge_fn
from clinical_eval.lexicon import URGENT, find_phrases

CORE_SLICES = ("note", "scan", "audio", "multimodal")
FLOOR = 0.70
MAX_DROP = 0.05

CLUSTER_TITLES = {
    "negation_missed": "Negated finding read as present",
    "ignored_modality": "Evidence sits in a modality the candidate dropped",
    "vocabulary_gap": "Red flag phrased outside the candidate's vocabulary",
    "false_alarm": "Urgent called on a record that is not urgent",
    "contested": "Doctors disagree: the adjudicated label is not settled truth",
    "other": "Other mislabel",
}


def case_parts(case: Case, decue: bool) -> dict[str, str]:
    parts = {"note": case.note, "scan": case.scan, "audio": case.audio}
    return decue_parts(parts) if decue else parts


def failure_mode(case: Case, pred: str, candidate: str) -> str:
    if case.contested:
        return "contested"
    full = case.text()
    for key in CANDIDATES[candidate].ignores:
        if getattr(case, key).strip():
            return "ignored_modality"
    if case.gold == "urgent" and pred != "urgent":
        if not find_phrases(full, URGENT, skip_negated=True):
            return "vocabulary_gap"
        return "other"
    if pred == "urgent" and case.gold != "urgent":
        if find_phrases(full, URGENT, skip_negated=False) and not find_phrases(
            full, URGENT, skip_negated=True
        ):
            return "negation_missed"
        return "false_alarm"
    return "other"


def _case_result(case: Case, candidate: str, judge: str, decue: bool) -> dict:
    parts = case_parts(case, decue)
    pred, evidence = predict(candidate, parts)
    supported, why = judge_fn(judge)("\n".join(v for v in parts.values() if v), pred, evidence)
    credit = round(sum(p == pred for p in case.panel) / len(case.panel), 4)
    return {
        "id": case.id,
        "slice": case.slice,
        "gold": case.gold,
        "panel": case.panel,
        "pred": pred,
        "evidence": evidence,
        "credit": credit,
        "correct": credit >= 0.5,
        "strict": pred == case.gold,
        "contested": case.contested,
        "grounded": supported,
        "judge_reason": why,
    }


def _mean(xs: list[float]) -> float:
    return round(sum(xs) / len(xs), 4) if xs else 0.0


def run_eval(cases: list[Case], candidate: str, judge: str = "rubric-judge", decue: bool = True) -> dict:
    if candidate not in CANDIDATES:
        raise ValueError(f"unknown candidate {candidate!r}; valid: {sorted(CANDIDATES)}")
    audit = calibrate(judge)
    if not audit["calibrated"]:
        raise GraderNotCalibrated(judge, audit)
    t0 = time.perf_counter()
    results = [_case_result(c, candidate, judge, decue) for c in cases]
    elapsed = (time.perf_counter() - t0) * 1000
    by_id = {c.id: c for c in cases}
    slices: dict[str, dict] = {}
    for name in [*CORE_SLICES, "regression"]:
        rs = [r for r in results if r["slice"] == name]
        if rs:
            slices[name] = {
                "n": len(rs),
                "score": _mean([r["credit"] for r in rs]),
                "strict": _mean([float(r["strict"]) for r in rs]),
                "grounded": _mean([float(r["grounded"]) for r in rs]),
                "contested": sum(r["contested"] for r in rs),
            }
    confusion = {g: dict.fromkeys(LABELS, 0) for g in LABELS}
    for r in results:
        confusion[r["gold"]][r["pred"]] += 1
    failures = []
    for r in sorted(results, key=lambda r: (r["contested"], r["id"])):
        if not r["correct"]:
            c = by_id[r["id"]]
            failures.append({**r, "mode": failure_mode(c, r["pred"], candidate)})
    modes = Counter(f["mode"] for f in failures)
    return {
        "candidate": candidate,
        "judge": judge,
        "decue": decue,
        "n": len(results),
        "overall": {
            "score": _mean([r["credit"] for r in results]),
            "grounded": _mean([float(r["grounded"]) for r in results]),
        },
        "slices": slices,
        "confusion": confusion,
        "failures": failures,
        "clusters": [
            {
                "mode": m,
                "title": CLUSTER_TITLES[m],
                "count": n,
                "cases": [f["id"] for f in failures if f["mode"] == m],
            }
            for m, n in modes.most_common()
        ],
        "grader": {
            k: audit[k]
            for k in ("judge", "n", "agreement", "kappa", "error_rate", "error_rate_ci95", "calibrated")
        },
        "telemetry": {
            "latency_ms_total": round(elapsed, 2),
            "tokens": 0,
            "cost_usd": 0.0,
            "note": "rule-based candidates make no model calls",
        },
    }


def deterministic_view(report: dict) -> dict:
    return {k: v for k, v in report.items() if k != "telemetry"}


def gate(report: dict, baseline: dict) -> dict:
    """Block when a slice is under the floor or has dropped more than MAX_DROP against the baseline."""
    reasons = []
    for name, s in report["slices"].items():
        base = baseline["slices"].get(name, {}).get("score", 0.0)
        if name != "regression" and s["score"] < FLOOR:
            reasons.append({"slice": name, "rule": "floor", "score": s["score"], "limit": FLOOR})
        if s["score"] < base - MAX_DROP - 1e-9:
            reasons.append(
                {
                    "slice": name,
                    "rule": "drop",
                    "score": s["score"],
                    "baseline": base,
                    "limit": round(base - MAX_DROP, 4),
                }
            )
    return {
        "passed": not reasons,
        "baseline": baseline["candidate"],
        "floor": FLOOR,
        "max_drop": MAX_DROP,
        "failing_slices": sorted({r["slice"] for r in reasons}),
        "reasons": reasons,
    }


def run_with_gate(cases: list[Case], candidate: str, judge: str, decue: bool) -> dict:
    report = run_eval(cases, candidate, judge, decue)
    base = report if candidate == BASELINE else run_eval(cases, BASELINE, judge, True)
    report["gate"] = gate(report, base)
    return report
