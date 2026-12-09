"""Offline eval: per-rule precision/recall over labelled cases, plus fix re-verification."""

from __future__ import annotations

import sys
from pathlib import Path

from . import engine
from .session import fid

FLOOR_F1 = 0.95


def run() -> dict:
    per: dict[str, dict[str, int]] = {r: {"tp": 0, "fp": 0, "fn": 0} for r in engine.RULES}
    fixes_ok = fixes_total = 0
    for case, expected in engine.EXPECTED.items():
        found = engine.check(engine.CASES[case]["items"])
        got = {fid(f) for f in found}
        for key in got | expected:
            rule = key.split(":", 1)[0]
            per[rule]["tp" if key in got and key in expected else "fp" if key in got else "fn"] += 1
        for f in (x for x in found if not x["blocked"]):
            fixes_total += 1
            patched = engine.apply_fix(engine.CASES[case]["items"], f["rule"], f["subject"])
            after = {fid(x) for x in engine.check(patched)}
            fixes_ok += fid(f) not in after and not (after - got)
    rows = []
    for rule, c in per.items():
        p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 1.0
        r = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 1.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        rows.append(
            {
                "rule": rule,
                "title": engine.RULES[rule]["title"],
                **c,
                "precision": round(p, 3),
                "recall": round(r, 3),
                "f1": round(f1, 3),
                "pass": f1 >= FLOOR_F1,
            }
        )
    fix_rate = fixes_ok / fixes_total if fixes_total else 1.0
    return {
        "rows": rows,
        "fix_verified": fixes_ok,
        "fix_total": fixes_total,
        "pass": all(r["pass"] for r in rows) and fix_rate == 1.0,
    }


def report(res: dict) -> str:
    lines = ["| rule | tp | fp | fn | precision | recall | f1 | pass |", "|---|---|---|---|---|---|---|---|"]
    lines += [
        f"| {r['rule']} | {r['tp']} | {r['fp']} | {r['fn']} | {r['precision']} | {r['recall']} | {r['f1']} | "
        f"{'yes' if r['pass'] else 'NO'} |"
        for r in res["rows"]
    ]
    lines.append(f"\nFixes re-verified: {res['fix_verified']}/{res['fix_total']}. Floor: F1 {FLOOR_F1}, fixes 100%.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    result = run()
    text = report(result)
    Path("eval-report.md").write_text("# Eval report\n\n" + text)
    print(text)
    sys.exit(0 if result["pass"] else 1)
