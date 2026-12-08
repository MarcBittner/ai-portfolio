"""Offline eval against seeded defects.

Labels are the mutations that were applied (the answer key), never the rubric's own output. Three measures:
finding precision/recall (overall and for every single check), whether each proposed patch clears its finding without adding a new one,
and whether the blast-radius gate blocks exactly the change designed to be oversized (all three
workspaces moved to the registry module: 3 x 11 = 33 against a limit of 12).
"""

from __future__ import annotations

from typing import Any

from .checks import BY_ID, assess
from .plan import make_proposal
from .repos import eval_cases

OVERSIZED = {"MOD-CONSUME"}


def run() -> dict[str, Any]:
    tp = dict.fromkeys(BY_ID, 0)
    fp, fn = dict(tp), dict(tp)
    fixes = fix_ok = blocks_ok = blocks_n = 0
    wrong: list[dict[str, Any]] = []
    cases = eval_cases()
    for c in cases:
        a = assess(c["files"])
        found = {x["check"] for x in a["findings"]}
        want = set(c["defects"])
        for cid in BY_ID:
            tp[cid] += cid in found and cid in want
            fp[cid] += cid in found and cid not in want
            fn[cid] += cid not in found and cid in want
        if found != want:
            wrong.append({"case": c["id"], "missed": sorted(want - found), "invented": sorted(found - want)})
        for cid in sorted(found & want):
            p = make_proposal(c["files"], cid)
            after = assess({**c["files"], **p["files"]})
            left = {x["check"] for x in after["findings"]}
            fixes += 1
            ok = cid not in left and left <= found - {cid}
            fix_ok += ok
            if not ok:
                wrong.append({"case": c["id"], "fix": cid, "left": sorted(left)})
            blocks_n += 1
            blocks_ok += p["blast"]["blocked"] == (cid in OVERSIZED)
    rows = []
    for cid in BY_ID:
        p = tp[cid] / (tp[cid] + fp[cid]) if tp[cid] + fp[cid] else 1.0
        r = tp[cid] / (tp[cid] + fn[cid]) if tp[cid] + fn[cid] else 1.0
        rows.append({"check": cid, "seeded": tp[cid] + fn[cid], "precision": round(p, 3), "recall": round(r, 3)})
    stp, sfp, sfn = sum(tp.values()), sum(fp.values()), sum(fn.values())
    out = {
        "cases": len(cases), "seeded_defects": stp + sfn,
        "precision": round(stp / (stp + sfp), 3), "recall": round(stp / (stp + sfn), 3),
        "fix_clears_rate": round(fix_ok / fixes, 3), "fixes_tried": fixes,
        "blast_gate_accuracy": round(blocks_ok / blocks_n, 3),
        "per_check": rows, "wrong": wrong,
        "gate": {"min_check": 0.9, "min_precision": 0.95, "min_recall": 0.95, "min_fix_clears": 1.0, "min_blast_accuracy": 1.0},
    }
    g = out["gate"]
    worst = min(min(r["precision"], r["recall"]) for r in rows)
    out["worst_check"] = worst
    out["gate_passed"] = (worst >= g["min_check"] and out["precision"] >= g["min_precision"] and out["recall"] >= g["min_recall"]
                          and out["fix_clears_rate"] >= g["min_fix_clears"]
                          and out["blast_gate_accuracy"] >= g["min_blast_accuracy"])
    return out


if __name__ == "__main__":
    r = run()
    print(f"cases={r['cases']} seeded={r['seeded_defects']} precision={r['precision']} recall={r['recall']} "
          f"fix_clears={r['fix_clears_rate']} ({r['fixes_tried']}) blast_gate={r['blast_gate_accuracy']} "
          f"gate={'PASS' if r['gate_passed'] else 'FAIL'}")
    for row in r["per_check"]:
        print(f"  {row['check']:<13} seeded={row['seeded']:<3} P={row['precision']:.2f} R={row['recall']:.2f}")
    for w in r["wrong"]:
        print("  WRONG", w)
    raise SystemExit(0 if r["gate_passed"] else 1)
