"""Offline eval: findings against the answer keys, fix verification, safe-plan check and the no-action control.

    python -m cellplan.evaluate        # prints the report and rewrites eval-report.md
"""

from __future__ import annotations

import sys
from pathlib import Path

from .checks import CODES
from .data import SCENARIOS
from .engine import review

FLOORS = {"f1": 1.0, "fix_verified": 1.0, "proposed_safe": 1.0, "no_action": 1.0, "wave_cap_respected": 1.0}


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3)}


def run() -> dict:
    per = {c: [0, 0, 0] for c in CODES}
    fixes_ok = fixes_total = safe_ok = safe_total = quiet_ok = quiet_total = cap_ok = cap_total = 0
    scenarios = {}
    for sid, sc in SCENARIOS.items():
        rev = review(sc.text)
        got = {f["id"] for f in rev["findings"]}
        for code in CODES:
            g = {i for i in got if i.startswith(code + ":")}
            e = {i for i in sc.expected if i.startswith(code + ":")}
            per[code][0] += len(g & e)
            per[code][1] += len(g - e)
            per[code][2] += len(e - g)
        for f in rev["findings"]:
            fixes_total += 1
            fixes_ok += f["fix"]["verified"]
        safe_total += 1
        safe_ok += rev["proposed"]["ready"]
        for w in rev["proposed"]["waves"]:
            cap_total += 1
            cap_ok += not w["over_cap"]
        if not sc.expected:
            quiet_total += 1
            quiet_ok += not rev["findings"]
        scenarios[sid] = {"expected": sorted(sc.expected), "found": sorted(got), "match": got == set(sc.expected),
                          "waves_requested": len(rev["requested"]["waves"]), "waves_proposed": len(rev["proposed"]["waves"])}
    tp, fp, fn = (sum(v[i] for v in per.values()) for i in range(3))
    metrics = {"f1": _prf(tp, fp, fn)["f1"], "fix_verified": round(fixes_ok / fixes_total, 3) if fixes_total else 1.0,
               "proposed_safe": round(safe_ok / safe_total, 3), "no_action": round(quiet_ok / quiet_total, 3) if quiet_total else 1.0,
               "wave_cap_respected": round(cap_ok / cap_total, 3) if cap_total else 1.0}
    return {"per_code": {k: _prf(*v) for k, v in per.items()}, "overall": _prf(tp, fp, fn), "scenarios": scenarios, "metrics": metrics, "floors": FLOORS,
            "passed": all(metrics[k] >= FLOORS[k] for k in FLOORS)}


def render(res: dict) -> str:
    lines = ["# Eval report (offline, deterministic)", "",
             f"{len(res['scenarios'])} change scenarios against one synthetic fleet, each with a stored answer key of the findings that must be raised. "
             "One scenario is a control with nothing wrong and must give no action.", "",
             "| finding | tp | fp | fn | precision | recall | f1 |", "|---|---|---|---|---|---|---|"]
    for code, m in res["per_code"].items():
        lines.append(f"| {code} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']} | {m['recall']} | {m['f1']} |")
    o = res["overall"]
    lines.append(f"| **all** | {o['tp']} | {o['fp']} | {o['fn']} | {o['precision']} | {o['recall']} | {o['f1']} |")
    lines += ["", "| scenario | expected | found | match |", "|---|---|---|---|"]
    for name, s in res["scenarios"].items():
        lines.append(f"| {name} | {len(s['expected'])} | {len(s['found'])} | {'yes' if s['match'] else 'NO'} |")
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
