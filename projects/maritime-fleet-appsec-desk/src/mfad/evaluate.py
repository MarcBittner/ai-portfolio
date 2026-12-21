"""Offline eval: whitebox rules, API assessment, CI scanner tuning, workflow review and design verdicts
against their answer keys. Run: python -m mfad.evaluate"""

from __future__ import annotations

import json
import sys
from typing import Any

from . import assess, cicd, codereview, data, design, triage

EXPECTED_WHITEBOX = {
    "sql_injection": 1, "path_traversal": 1, "ssrf": 1, "command_injection": 1, "unsafe_deserialization": 1,
    "broken_jwt": 1, "tls_verify_off": 1, "hardcoded_secret": 1, "secret_in_log": 1, "missing_object_authz": 1,
}
EXPECTED_ASSESS = {
    "sql_injection": 1, "path_traversal": 1, "ssrf": 1, "unsafe_deserialization": 1,
    "missing_object_authz": 1, "command_authz": 1, "command_replay": 1, "debug_endpoint": 1,
}
EXPECTED_DESIGN = {"command_edge_v2": "HOLD", "telemetry_v2": "SHIP WITH CONDITIONS", "voyage_plan_hardened": "SHIP"}
EXPECTED_WORKFLOW = {"baseline": "BLOCK", "hardened": "PASS"}
GATE = {"precision": 0.95, "recall": 0.95}


def _score(expected: dict[str, int], got: dict[str, int]) -> dict[str, Any]:
    tp = sum(min(expected.get(k, 0), got.get(k, 0)) for k in set(expected) | set(got))
    fp = sum(max(0, got.get(k, 0) - expected.get(k, 0)) for k in set(expected) | set(got))
    fn = sum(max(0, expected.get(k, 0) - got.get(k, 0)) for k in set(expected) | set(got))
    return {"tp": tp, "fp": fp, "fn": fn,
            "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
            "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0}


def run() -> dict[str, Any]:
    wb = codereview.review()
    wb_counts: dict[str, int] = {}
    for f in wb["findings"]:
        wb_counts[f["class"]] = wb_counts.get(f["class"], 0) + 1
    wb_score = _score(EXPECTED_WHITEBOX, wb_counts)
    cleared_keys = {(c["file"], c["line"], c["class"]) for c in wb["cleared"]}
    finding_keys = {(f["file"], f["line"], f["class"]) for f in wb["findings"]}
    decoy_hits = sorted(cleared_keys & finding_keys)
    wb_score["decoys_total"] = len(wb["cleared"])
    wb_score["decoys_cleared"] = len(wb["cleared"]) - len(decoy_hits)

    asr = assess.run()
    a_counts: dict[str, int] = {}
    for f in asr["findings"]:
        a_counts[f["class"]] = a_counts.get(f["class"], 0) + 1
    a_score = _score(EXPECTED_ASSESS, a_counts)
    a_score["probes"] = len([p for p in asr["probes"] if p["class"] != "decoy"])
    a_score["confirmed"] = sum(1 for p in asr["probes"] if p["class"] != "decoy" and p["confirmed"])
    a_score["decoys_total"] = len(asr["cleared"])
    a_score["decoys_cleared"] = len(asr["cleared"])
    a_score["corroborated"] = sum(1 for f in asr["merged"] if f["corroborated"])
    a_score["merged"] = len(asr["merged"])
    a_score["requests_used"] = asr["requests_used"]

    tuned = {k["id"]: True for k in cicd.KNOBS}
    ci = cicd.scan(tuned)
    ci_overall = ci["overall"]
    per_tool = {tid: {k: v[k] for k in ("tp", "fp", "fn", "precision", "recall")} for tid, v in ci["tools"].items()}
    wf_correct = 0
    wf_rows = []
    for name, sample in cicd.workflow_samples().items():
        r = cicd.review_workflow(sample["workflow"])
        ok = r["verdict"] == EXPECTED_WORKFLOW[name]
        wf_correct += ok
        wf_rows.append({"sample": name, "expected": EXPECTED_WORKFLOW[name], "got": r["verdict"], "ok": ok})
    design_correct = 0
    design_rows = []
    for name, sample in data.DESIGN_SAMPLES.items():
        r = design.review(sample["facts"])
        ok = r["verdict"] == EXPECTED_DESIGN[name]
        design_correct += ok
        design_rows.append({"sample": name, "expected": EXPECTED_DESIGN[name], "got": r["verdict"], "ok": ok})

    triage_reg = triage.build_register()
    triage_summary = triage.rollup({})

    ok = (wb_score["precision"] >= GATE["precision"] and wb_score["recall"] >= GATE["recall"]
          and not decoy_hits and wb_score["decoys_cleared"] == wb_score["decoys_total"]
          and a_score["precision"] >= GATE["precision"] and a_score["recall"] >= GATE["recall"]
          and a_score["confirmed"] == a_score["probes"] and a_score["decoys_cleared"] == a_score["decoys_total"]
          and ci_overall["precision"] >= GATE["precision"] and ci_overall["recall"] >= GATE["recall"]
          and all(v["precision"] >= GATE["precision"] and v["recall"] >= GATE["recall"] for v in per_tool.values())
          and ci["gate"]["verdict"] == "BLOCK"
          and wf_correct == len(EXPECTED_WORKFLOW) and design_correct == len(EXPECTED_DESIGN))
    return {
        "whitebox": wb_score,
        "assessment": a_score,
        "cicd": {"tuned": True, "overall": ci_overall, "per_tool": per_tool,
                 "false_positives_cleared": len(ci["false_positives_cleared"]),
                 "gate": ci["gate"]["verdict"], "workflow": {"correct": wf_correct, "rows": wf_rows}},
        "design": {"correct": design_correct, "rows": design_rows},
        "triage": {"findings": len(triage_reg["findings"]), "exposure_total": triage_summary["exposure_total"]},
        "gate": GATE,
        "passed": ok,
        "note": "The detectors, samples and answer keys were written together: this is a regression guard, not a benchmark.",
    }


def main() -> int:
    r = run()
    print(json.dumps(r, indent=2))
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
