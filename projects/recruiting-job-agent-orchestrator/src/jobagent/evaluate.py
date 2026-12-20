"""Offline eval: per-rule precision/recall, and whether the agent loop ends every sample search clean."""

from __future__ import annotations

import sys
from pathlib import Path

from . import engine
from .session import Session, fid

FLOOR_F1 = 0.95
MAX_TICKS = 4


def loop(case: str) -> dict:
    s = Session(engine.CASES[case]["state"], case)
    ticks = 0
    while s.findings() and ticks < MAX_TICKS:
        ticks += 1
        for f in s.findings():
            if f["blocked"]:
                return {"case": case, "ticks": ticks, "clean": False, "duplicates": 0}
            s.approve(fid(f), "eval-bot")
            s.apply(fid(f))
    applied = [a["id"] for a in s.audit if a["action"].startswith("apply")]
    return {"case": case, "ticks": ticks, "clean": not s.findings(), "duplicates": len(applied) - len(set(applied))}


def run() -> dict:
    per: dict[str, dict[str, int]] = {r: {"tp": 0, "fp": 0, "fn": 0} for r in engine.RULES}
    for case, expected in engine.EXPECTED.items():
        got = {fid(f) for f in engine.check(engine.CASES[case]["state"])}
        for key in got | expected:
            rule = key.split(":", 1)[0]
            per[rule]["tp" if key in got and key in expected else "fp" if key in got else "fn"] += 1
    rows = []
    for rule, c in per.items():
        p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 1.0
        r = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 1.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        rows.append(
            {"rule": rule, "title": engine.RULES[rule]["title"], **c, "precision": round(p, 3), "recall": round(r, 3),
             "f1": round(f1, 3), "pass": f1 >= FLOOR_F1}
        )
    loops = [loop(c) for c in engine.CASES]
    loops_ok = all(x["clean"] and x["duplicates"] == 0 for x in loops)
    return {"rows": rows, "loops": loops, "pass": all(r["pass"] for r in rows) and loops_ok}


def report(res: dict) -> str:
    lines = ["| rule | tp | fp | fn | precision | recall | f1 | pass |", "|---|---|---|---|---|---|---|---|"]
    lines += [
        f"| {r['rule']} | {r['tp']} | {r['fp']} | {r['fn']} | {r['precision']} | {r['recall']} | {r['f1']} | "
        f"{'yes' if r['pass'] else 'NO'} |"
        for r in res["rows"]
    ]
    lines += ["", "| sample | ticks to clean | clean | duplicate effects |", "|---|---|---|---|"]
    lines += [f"| {x['case']} | {x['ticks']} | {'yes' if x['clean'] else 'NO'} | {x['duplicates']} |" for x in res["loops"]]
    lines.append(f"\nFloors: F1 {FLOOR_F1}; every sample search ends clean in at most {MAX_TICKS} ticks with no duplicate effect.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    result = run()
    text = report(result)
    Path("eval-report.md").write_text("# Eval report\n\n" + text)
    print(text)
    sys.exit(0 if result["pass"] else 1)
