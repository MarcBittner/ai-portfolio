"""Offline eval: root-cause detection, fix verification, gating and no-action control vs answer keys.

    python -m netreview.evaluate        # prints the report and rewrites eval-report.md
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import netfilter as nf
from .checks import RULES, build_fix, evaluate, run_intents
from .data import SCENARIOS

FLOORS = {"f1": 1.0, "fix_verified": 1.0, "gating": 1.0, "no_action": 1.0, "evidence": 1.0}


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3)}


def run() -> dict:
    per_rule = {rid: [0, 0, 0] for rid in RULES}
    fixes_ok = fixes_total = gate_ok = gate_total = quiet_ok = quiet_total = ev_ok = ev_total = 0
    scenarios = {}
    for name, sc in SCENARIOS.items():
        cfg = nf.parse(sc.config)
        results = run_intents(cfg)
        found = evaluate(cfg, results)
        got = {f.key for f in found}
        for rid in RULES:
            g = {x for x in got if x[0] == rid}
            k = {x for x in sc.key if x[0] == rid}
            per_rule[rid][0] += len(g & k)
            per_rule[rid][1] += len(g - k)
            per_rule[rid][2] += len(k - g)
        blocked = set()
        for f in found:
            fix = build_fix(sc.config, cfg, f, results)
            gate_total += 1
            gate_ok += (f.key in sc.blocked) == fix["blast"]["blocked"]
            if fix["blast"]["blocked"]:
                blocked.add(f.key)
            else:
                fixes_total += 1
                fixes_ok += fix["verified"]
            for e in f.evidence:
                ev_total += 1
                ev_ok += bool(e["text"]) and cfg.text_at(e["line"]).strip() == e["text"]
        if not sc.key:
            quiet_total += 1
            quiet_ok += not found
        scenarios[name] = {"found": sorted(f"{a} {b}" for a, b in got), "expected": sorted(f"{a} {b}" for a, b in sc.key),
                           "blocked": sorted(f"{a} {b}" for a, b in blocked), "match": got == set(sc.key)}
    tp, fp, fn = (sum(v[i] for v in per_rule.values()) for i in range(3))
    overall = _prf(tp, fp, fn)
    metrics = {"f1": overall["f1"], "fix_verified": round(fixes_ok / fixes_total, 3),
               "gating": round(gate_ok / gate_total, 3), "no_action": round(quiet_ok / quiet_total, 3),
               "evidence": round(ev_ok / ev_total, 3)}
    return {"per_rule": {k: _prf(*v) for k, v in per_rule.items()}, "overall": overall, "scenarios": scenarios,
            "metrics": metrics, "floors": FLOORS, "passed": all(metrics[k] >= FLOORS[k] for k in FLOORS)}


def render(res: dict) -> str:
    lines = ["# Eval report (offline, deterministic)", "",
             f"{len(res['scenarios'])} seeded node snapshots, each with a stored answer key. Two have no problem "
             "(`clean-baseline`, `noisy-alert`) and must produce no action.", "",
             "| rule | tp | fp | fn | precision | recall | f1 |", "|---|---|---|---|---|---|---|"]
    for rid, m in res["per_rule"].items():
        lines.append(f"| {rid} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']} | {m['recall']} | {m['f1']} |")
    o = res["overall"]
    lines.append(f"| **all** | {o['tp']} | {o['fp']} | {o['fn']} | {o['precision']} | {o['recall']} | {o['f1']} |")
    lines += ["", "| scenario | expected root causes | found | match |", "|---|---|---|---|"]
    for name, s in res["scenarios"].items():
        lines.append(f"| {name} | {'; '.join(s['expected']) or 'none'} | {'; '.join(s['found']) or 'none'} | "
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
