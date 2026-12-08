"""Offline eval: cause detection, fix verification, ready-gate, no-action control, risk sources and sample replay.

    python -m idrollout.evaluate        # prints the report and rewrites eval-report.md
"""

from __future__ import annotations

import sys
from pathlib import Path

from .data import CUSTOMERS
from .engine import review
from .plan import parse_inventory
from .validate import CAUSES

FLOORS = {"f1": 1.0, "fix_verified": 1.0, "samples_explained": 1.0, "no_action": 1.0, "risk_sources": 1.0, "generated_replay": 1.0}


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3)}


def _source_ok(inv, risk: dict) -> bool:
    s = risk["source"]
    if s["kind"] == "notes":
        return bool(s["quote"]) and s["quote"] in inv.notes
    ids = set(inv.resources) | {m["id"] for m in inv.machines} | {"idp"}
    return s["ref"] in ids and bool(s["quote"])


def run() -> dict:
    per_cause = {c: [0, 0, 0] for c in CAUSES}
    fixes_ok = fixes_total = expl_ok = expl_total = quiet_ok = quiet_total = src_ok = src_total = gen_ok = gen_total = 0
    customers = {}
    for cid, cust in CUSTOMERS.items():
        res = review(cust.text)
        inv = parse_inventory(cust.text)
        dep = res["deployed"]
        diags = dep["diagnoses"] if dep else []
        got = {d["code"] for d in diags}
        for code in CAUSES:
            per_cause[code][0] += code in got and code in cust.causes
            per_cause[code][1] += code in got and code not in cust.causes
            per_cause[code][2] += code not in got and code in cust.causes
        for d in diags:
            fixes_total += 1
            fixes_ok += d["fix"]["verified"]
        gen = res["generated"]
        gen_total += 1
        gen_ok += gen["ready"]
        if dep:
            failed = {r["id"] for r in dep["replay"] if not r["pass"]}
            cited = {e["ref"] for d in diags for e in d["evidence"] if e["kind"] == "sample" and d["code"] != "UNEXPLAINED"}
            expl_total += len(failed)
            expl_ok += len(failed & cited)
            if diags and not (dep["after_fix"] and dep["after_fix"]["passed"]):
                expl_total += 1
        if not cust.causes:
            quiet_total += 1
            quiet_ok += bool(dep is None or dep["no_action"])
        for r in res["plan"]["risks"]:
            src_total += 1
            src_ok += _source_ok(inv, r)
        customers[cid] = {"expected": sorted(cust.causes), "found": sorted(got), "match": got == set(cust.causes),
                          "samples": gen["samples_total"], "risks": len(res["plan"]["risks"])}
    tp, fp, fn = (sum(v[i] for v in per_cause.values()) for i in range(3))
    overall = _prf(tp, fp, fn)
    metrics = {"f1": overall["f1"], "fix_verified": round(fixes_ok / fixes_total, 3),
               "samples_explained": round(expl_ok / expl_total, 3) if expl_total else 1.0, "no_action": round(quiet_ok / quiet_total, 3),
               "risk_sources": round(src_ok / src_total, 3), "generated_replay": round(gen_ok / gen_total, 3)}
    return {"per_cause": {k: _prf(*v) for k, v in per_cause.items()}, "overall": overall, "customers": customers,
            "metrics": metrics, "floors": FLOORS, "passed": all(metrics[k] >= FLOORS[k] for k in FLOORS)}


def render(res: dict) -> str:
    lines = ["# Eval report (offline, deterministic)", "",
             f"{len(res['customers'])} synthetic customers, each with a stored answer key of expected causes. "
             "Two have nothing wrong in their deployed configuration (or none deployed) and must give no action.", "",
             "| cause | tp | fp | fn | precision | recall | f1 |", "|---|---|---|---|---|---|---|"]
    for code, m in res["per_cause"].items():
        lines.append(f"| {code} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']} | {m['recall']} | {m['f1']} |")
    o = res["overall"]
    lines.append(f"| **all** | {o['tp']} | {o['fp']} | {o['fn']} | {o['precision']} | {o['recall']} | {o['f1']} |")
    lines += ["", "| customer | expected causes | found | match |", "|---|---|---|---|"]
    for name, s in res["customers"].items():
        lines.append(f"| {name} | {', '.join(s['expected']) or 'none'} | {', '.join(s['found']) or 'none'} | "
                     f"{'yes' if s['match'] else 'NO'} |")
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
