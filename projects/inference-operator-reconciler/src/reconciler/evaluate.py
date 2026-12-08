"""Eval: each case injects one known cause (the answer key is the injection, not the diagnoser's output)."""

from __future__ import annotations

import sys

from . import reconcile as rc
from . import scenarios as sc

SEEDS = 12
FLOOR = 0.95


def run() -> dict:
    rows = {}
    for kind in sc.KINDS:
        n = ok_cause = ok_fix = 0
        for seed in range(SEEDS):
            r = sc.run(kind, seed)
            d = r["diagnosis"]
            n += 1
            ok_cause += d["cause"] == r["truth"]
            if not d["degraded"]:
                ok_fix += d["options"] == []
            else:
                top = d["options"][0] if d["options"] else None
                p = rc.plan(r["cluster"], {**r["spec"], **top["patch"]}) if top else None
                ok_fix += bool(p and p["ok"] and top["meets_concurrency"] and top["replicas"] >= r["spec"]["replicas"])
        rows[kind] = dict(label=sc.KINDS[kind], cases=n, cause_accuracy=round(ok_cause / n, 3), fix_valid=round(ok_fix / n, 3))
    worst = min(min(v["cause_accuracy"], v["fix_valid"]) for v in rows.values())
    return dict(rows=rows, cases=SEEDS * len(rows), floor=FLOOR, worst=worst, passed=worst >= FLOOR)


if __name__ == "__main__":
    rep = run()
    for k, v in rep["rows"].items():
        print(f"{k:12} cases={v['cases']} cause={v['cause_accuracy']:.2f} fix_valid={v['fix_valid']:.2f}  {v['label']}")
    print("PASS" if rep["passed"] else "FAIL", f"worst={rep['worst']} floor={rep['floor']}")
    sys.exit(0 if rep["passed"] else 1)
