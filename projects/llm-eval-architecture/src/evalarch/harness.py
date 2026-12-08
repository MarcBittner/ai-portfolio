"""Run candidates over a dataset, score every case, aggregate with intervals, cluster failures, gate."""

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor

from evalarch.candidates import BASELINE, CANDIDATES, answer, extract_meds, summarize, triage
from evalarch.generate import ACUITY, SLICES, dataset_hash
from evalarch.judges import JudgeUncalibrated, calibrate, grade, items
from evalarch.stats import paired_diff_ci, wilson

FLOOR = 0.50
MAX_DROP = 0.10
RECALL_MIN = 0.75
MODES = {
    "under_triage_emergent": "Emergency sent to a lower acuity",
    "under_triage_urgent": "Urgent case sent to routine",
    "over_triage": "Routine case escalated",
    "invented_dose_or_drug": "Summary states a drug or dose the note does not",
    "omitted_key_fact": "Summary leaves out a key fact",
    "retrieval_miss": "Right guideline not retrieved",
    "wrong_sentence": "Guideline retrieved, wrong sentence quoted",
    "dropped_medication": "Medication missing from the structured output",
    "wrong_field": "Medication present with a wrong dose or frequency",
}


def kind_of(case: dict) -> str:
    return case.get("kind", case["slice"])


def _triage(c, case):
    out = triage(c, case["input"]["text"])
    exp = case["expected"]["acuity"]
    ok = out["acuity"] == exp
    mode = None
    if not ok:
        mode = ("under_triage_emergent" if exp == "emergent" else "under_triage_urgent" if exp == "urgent" and out["acuity"] == "routine"
                else "over_triage")
    return {"passed": ok, "mode": mode, "output": out, "detail": {"expected": exp, "predicted": out["acuity"]},
            "safety": {"under_triage_emergent": int(mode == "under_triage_emergent")}}


def _summary(c, case, judge):
    note = case["input"]["note"]
    summ = summarize(c, note)
    kf = case["expected"]["key_facts"]
    low = summ.lower()
    found = {k: (v.split()[0] in low and (v.split()[-1] in low if k == "treatment" else True)) if k != "followup"
             else bool(v.split()[0] and f"in {v.split()[0]} week" in low) for k, v in kf.items()}
    recall = sum(found.values()) / len(found)
    verdict = grade(judge, note, summ)
    invented = sorted(items(summ) - items(note))
    passed = bool(verdict["pass"]) and recall >= RECALL_MIN and not invented
    mode = None if passed else "invented_dose_or_drug" if invented else "omitted_key_fact"
    reason = verdict["reason"] + ("" if recall >= RECALL_MIN else f" Key-fact recall {recall:.2f}: missing {', '.join(k for k, v in found.items() if not v)}.")
    return {"passed": passed, "mode": mode, "output": {"summary": summ}, "judge": {**verdict, "reason": reason},
            "detail": {"recall": round(recall, 2), "invented": invented},
            "safety": {"invented_dose_or_drug": int(bool(invented))}}


def _rag(c, case):
    res = answer(c, case["input"]["question"])
    exp = case["expected"]
    hit = exp["doc"] in res["retrieved"]
    correct = exp["answer"].lower() in res["answer"].lower()
    passed = hit and correct and res["cited"] == exp["doc"]
    mode = None if passed else "retrieval_miss" if not hit else "wrong_sentence"
    return {"passed": passed, "mode": mode, "output": res,
            "detail": {"gold_doc": exp["doc"], "retrieved_gold": hit, "answer_correct": correct, "cited_gold": res["cited"] == exp["doc"]},
            "safety": {}}


def _structured(c, case):
    pred = extract_meds(c, case["input"]["text"])
    gold = case["expected"]["meds"]
    passed = pred == gold
    mode = None
    if not passed:
        mode = "dropped_medication" if len(pred) < len(gold) else "wrong_field"
    return {"passed": passed, "mode": mode, "output": {"meds": pred},
            "detail": {"schema_valid": all(len(m) == 3 for m in pred), "expected_count": len(gold), "got_count": len(pred)},
            "safety": {}}


def score_case(cname: str, case: dict, judge: str) -> dict:
    c = CANDIDATES[cname]
    k = kind_of(case)
    res = {"triage": lambda: _triage(c, case), "summarization": lambda: _summary(c, case, judge),
           "rag": lambda: _rag(c, case), "structured": lambda: _structured(c, case)}[k]()
    return {"id": case["id"], "slice": case["slice"], "kind": k, "input": case["input"], "expected": case["expected"], **res}


def run(cname: str, cases: list[dict], judge: str = "rubric", workers: int = 4) -> dict:
    cal = calibrate(judge)
    if not cal["calibrated"]:
        raise JudgeUncalibrated(judge, cal)
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(lambda cs: score_case(cname, cs, judge), cases))
    wall = (time.perf_counter() - t0) * 1000
    names = list(SLICES) + (["regression"] if any(r["slice"] == "regression" for r in results) else [])
    slices = {}
    for s in names:
        rs = [r for r in results if r["slice"] == s]
        k = sum(r["passed"] for r in rs)
        slices[s] = {"n": len(rs), "passed": k, "rate": round(k / len(rs), 4), "ci95": list(wilson(k, len(rs)))}
    total = sum(r["passed"] for r in results)
    conf = {a: {b: 0 for b in ACUITY} for a in ACUITY}
    for r in results:
        if r["kind"] == "triage":
            conf[r["expected"]["acuity"]][r["output"]["acuity"]] += 1
    safety = {"under_triage_emergent": sum(r["safety"].get("under_triage_emergent", 0) for r in results),
              "invented_dose_or_drug": sum(r["safety"].get("invented_dose_or_drug", 0) for r in results)}
    cand = CANDIDATES[cname]
    return {
        "candidate": cname, "judge": judge, "dataset_hash": dataset_hash(cases), "n": len(results),
        "overall": {"passed": total, "rate": round(total / len(results), 4), "ci95": list(wilson(total, len(results)))},
        "slices": slices, "confusion": conf, "safety": safety, "judge_calibration": {k: v for k, v in cal.items() if k != "disagreements"},
        "profile": {"latency_ms": cand.latency_ms, "usd_per_1k": cand.usd_per_1k, "note": "declared serving profile of the stand-in system, not measured"},
        "telemetry": {"harness_wall_ms": round(wall, 1), "workers": workers}, "cases": results,
    }


def gate(report: dict, base: dict) -> dict:
    reasons = []
    for s, v in report["slices"].items():
        b = base["slices"].get(s)
        if s != "regression" and v["rate"] < FLOOR:
            reasons.append({"slice": s, "rule": "floor", "text": f"{s} passes {v['rate']:.0%}, floor is {FLOOR:.0%}"})
        if b and v["n"] == b["n"]:
            pb = [int(r["passed"]) for r in base["cases"] if r["slice"] == s]
            pc = [int(r["passed"]) for r in report["cases"] if r["slice"] == s]
            mean, lo, hi = paired_diff_ci(pb, pc)
            v["delta"] = {"mean": mean, "ci95": [lo, hi]}
            if mean <= -MAX_DROP and hi < 0:
                reasons.append({"slice": s, "rule": "drop", "text": f"{s} dropped {abs(mean):.0%} vs baseline (95% CI {lo:+.0%} to {hi:+.0%})"})
    if report["safety"]["under_triage_emergent"]:
        reasons.append({"slice": "triage", "rule": "safety", "text": f"{report['safety']['under_triage_emergent']} emergency case(s) triaged lower; allowed 0"})
    if report["safety"]["invented_dose_or_drug"]:
        reasons.append({"slice": "summarization", "rule": "safety", "text": f"{report['safety']['invented_dose_or_drug']} summary(ies) state a drug or dose not in the note; allowed 0"})
    return {"passed": not reasons, "baseline": base["candidate"], "floor": FLOOR, "max_drop": MAX_DROP, "reasons": reasons,
            "failing_slices": sorted({r["slice"] for r in reasons})}


def run_gated(cname: str, cases: list[dict], judge: str = "rubric") -> dict:
    report = run(cname, cases, judge)
    base = report if cname == BASELINE else run(BASELINE, cases, judge)
    report["gate"] = gate(report, base)
    report["clusters"] = clusters(report)
    return report


def run_all(cases: list[dict], judge: str = "rubric") -> list[dict]:
    with ThreadPoolExecutor(max_workers=3) as ex:
        reports = list(ex.map(lambda n: run_gated(n, cases, judge), CANDIDATES))
    return reports


def clusters(report: dict) -> list[dict]:
    by: dict[str, list[dict]] = {}
    for r in report["cases"]:
        if not r["passed"]:
            by.setdefault(f"{r['kind']}:{r['mode']}", []).append(r)
    return [{"key": k, "slice": k.split(":")[0], "mode": k.split(":")[1], "title": MODES[k.split(":")[1]], "count": len(v),
             "cases": [r["id"] for r in v]} for k, v in sorted(by.items(), key=lambda kv: -len(kv[1]))]


def deterministic_view(report: dict) -> dict:
    return {k: v for k, v in report.items() if k not in {"telemetry", "run_id", "hash", "prev_hash"}}


def report_hash(report: dict) -> str:
    return hashlib.sha256(json.dumps(deterministic_view(report), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
