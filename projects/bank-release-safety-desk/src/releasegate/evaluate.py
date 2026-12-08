"""Offline eval: findings against hand-labelled requests, fix re-verification, simulation sanity."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from . import rollout, rules
from .data import SAMPLES
from .intake import extract

CTX = {"budget_used": 9.0}
LABELS = {
    "month-end-migration": {"CH-001", "CH-002", "CH-003", "CH-004", "CH-006", "CH-009"},
    "limit-config": set(),
    "iam-and-nodes": {"CH-002", "CH-005", "CH-009"},
    "library-bump": set(),
}
EXTRA = {
    "weekend-hotfix": ("Hotfix for payments-router v1.9, code only, no schema change. Behind a feature flag, pilot bank first. "
                       "Planned Saturday 11am Pacific. Rollback is to revert the image, tested in staging.", {"CH-003"}),
    "nullable-column": ("Deploy ledger-sync v4.0. A Postgres migration adds a nullable column to the entries table (about 2 million rows), expand and contract style. "
                        "Tenant ring rollout with a pilot bank. Planned Tuesday 10am Pacific. Rollback is tested in staging. It was tested in staging with 2 million rows.", set()),
    "no-rollback": ("Deploy notify-service v7.2. Code only, no schema change. Tenant ring rollout, pilot first. Planned Thursday 10am Pacific.", {"CH-004"}),
    "unrehearsed-index": ("Deploy search-api v1.3. A Postgres migration adds an index to the applicants table (about 20 million rows), expand and contract style. "
                          "Tenant ring rollout with a pilot bank. Planned Tuesday 10am Pacific. Rollback is tested. It was tested in staging with 5 thousand rows.", {"CH-006"}),
}
FLOORS = {"f1": 0.95, "fix_clears": 1.0, "gate_catches_defect": 1.0, "burn_improvement": 1.0}
REPORT = Path(__file__).resolve().parents[2] / "eval-report.md"


def cases() -> dict[str, tuple[str, set[str]]]:
    out = {k: (v["text"], LABELS[k]) for k, v in SAMPLES.items()}
    out.update(EXTRA)
    return out


def run() -> dict:
    per = {rid: {"tp": 0, "fp": 0, "fn": 0} for rid in rules.RULES if rid not in ("CH-007", "CH-008")}
    fix_ok = caught = burn_ok = defects = 0
    detail = []
    cs = cases()
    for name, (text, expected) in cs.items():
        spec, _ = extract(text)
        got = {f["rule_id"] for f in rules.evaluate(spec, CTX)}
        for rid in per:
            per[rid]["tp"] += rid in got and rid in expected
            per[rid]["fp"] += rid in got and rid not in expected
            per[rid]["fn"] += rid not in got and rid in expected
        cleared = not rules.evaluate(rules.apply_all(spec, CTX), CTX)
        fix_ok += cleared
        sim = rollout.simulate(spec, rollout.plan(spec, rules.evaluate(spec, CTX), CTX), CTX)
        if sim["defect"]:
            defects += 1
            caught += sim["rolled_back"]
            burn_ok += sim["gated_burn_min"] < sim["big_bang_burn_min"]
        detail.append({"case": name, "expected": sorted(expected), "got": sorted(got), "fix_clears": cleared, "defect_caught": sim["rolled_back"]})
    out = {}
    for rid, c in per.items():
        p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 1.0
        r = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 1.0
        out[rid] = {**c, "precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}
    metrics = {"f1": round(min(m["f1"] for m in out.values()), 3), "fix_clears": round(fix_ok / len(cs), 3),
               "gate_catches_defect": round(caught / defects, 3) if defects else 1.0,
               "burn_improvement": round(burn_ok / defects, 3) if defects else 1.0}
    passed = all(metrics[k] >= v for k, v in FLOORS.items())
    return {"per_rule": out, "metrics": metrics, "floors": FLOORS, "cases": detail, "passed": passed, "n_cases": len(cs)}


def report(res: dict) -> str:
    lines = [f"# Eval report ({res['n_cases']} labelled requests)", "", "| rule | tp | fp | fn | precision | recall | f1 |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {k} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']} | {m['recall']} | {m['f1']} |" for k, m in res["per_rule"].items()]
    lines += ["", "| metric | value | floor |", "|---|---|---|"]
    lines += [f"| {k} | {v} | {res['floors'][k]} |" for k, v in res["metrics"].items()]
    lines += ["", f"Regression gate: {'PASS' if res['passed'] else 'FAIL'}", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    res = run()
    REPORT.write_text(report(res))
    print(json.dumps(res["metrics"]), "PASS" if res["passed"] else "FAIL")
    sys.exit(0 if res["passed"] else 1)
