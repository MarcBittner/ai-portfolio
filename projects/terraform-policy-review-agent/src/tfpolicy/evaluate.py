"""Offline eval: policy detection, fix verification and blast-radius gating vs answer keys.

    python -m tfpolicy.evaluate        # prints the report and rewrites eval-report.md
"""

from __future__ import annotations

import sys
from pathlib import Path

from .compose import find_duplicates
from .data import BLOCKED_KEY, COMPOSE_KEY, KEYS, SAMPLES
from .plan import Plan
from .policies import RULES, build_fix, evaluate, verify_fix

FLOORS = {"f1": 0.95, "fix_verified": 1.0, "gating": 1.0, "refactor": 1.0}


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3),
            "f1": round(f1, 3)}


def run() -> dict:
    per_rule = {rid: [0, 0, 0] for rid in RULES}
    fixes_ok = fixes_total = gate_ok = gate_total = refactor_ok = refactor_total = 0
    plans = {}
    for name, builder in SAMPLES.items():
        plan = Plan.parse(builder())
        found = evaluate(plan)
        got = {(f.rule_id, f.address) for f in found}
        key = KEYS[name]
        for rid in RULES:
            g = {x for x in got if x[0] == rid}
            k = {x for x in key if x[0] == rid}
            per_rule[rid][0] += len(g & k)
            per_rule[rid][1] += len(g - k)
            per_rule[rid][2] += len(k - g)
        blocked = set()
        for f in found:
            fix = build_fix(plan, f)
            gate_total += 1
            if fix["blast"]["blocked"]:
                blocked.add(f.id)
            gate_ok += (f.id in BLOCKED_KEY[name]) == fix["blast"]["blocked"]
            fixes_total += 1
            fixes_ok += verify_fix(plan, f, fix["after"])
        refactor_total += 1
        refactor_ok += {d["resource_type"] for d in find_duplicates(plan)} == COMPOSE_KEY[name]
        plans[name] = {"findings": len(got), "expected": len(key), "blocked": sorted(blocked)}
    tp, fp, fn = (sum(v[i] for v in per_rule.values()) for i in range(3))
    overall = _prf(tp, fp, fn)
    metrics = {"f1": overall["f1"], "fix_verified": round(fixes_ok / fixes_total, 3),
               "gating": round(gate_ok / gate_total, 3),
               "refactor": round(refactor_ok / refactor_total, 3)}
    return {"per_rule": {k: _prf(*v) for k, v in per_rule.items()}, "overall": overall,
            "plans": plans, "metrics": metrics, "floors": FLOORS,
            "passed": all(metrics[k] >= FLOORS[k] for k in FLOORS)}


def render(res: dict) -> str:
    lines = ["# Eval report (offline, deterministic)", "",
             "Three plans: `main` (5 seeded problems, 1 refactor), `clean` (0 problems, "
             "false-positive control), `holdout` (6 problems incl. deleted and unset resources).", "",
             "| rule | tp | fp | fn | precision | recall | f1 |", "|---|---|---|---|---|---|---|"]
    for rid, m in res["per_rule"].items():
        lines.append(f"| {rid} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']} | "
                     f"{m['recall']} | {m['f1']} |")
    o = res["overall"]
    lines.append(f"| **all** | {o['tp']} | {o['fp']} | {o['fn']} | {o['precision']} | "
                 f"{o['recall']} | {o['f1']} |")
    lines += ["", "| metric | value | floor |", "|---|---|---|"]
    lines += [f"| {k} | {v} | {res['floors'][k]} |" for k, v in res["metrics"].items()]
    lines += ["", f"Gate: **{'PASS' if res['passed'] else 'FAIL'}**", ""]
    return "\n".join(lines)


def main() -> int:
    res = run()
    text = render(res)
    print(text)
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
