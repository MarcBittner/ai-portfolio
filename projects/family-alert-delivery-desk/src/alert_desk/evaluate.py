"""Eval: five failure cases, five seeded family lists each. The expected fix for a case is
written down from the fault that was injected, not taken from the planner's output."""

from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

from . import planner, sim

SEEDS = range(1, 6)
# Written at image build time: 400 simulations are too slow for a half-CPU host.
BAKED = Path(__file__).with_name("eval.json")


@lru_cache(maxsize=1)
def run_eval() -> dict:
    if BAKED.exists():
        return json.loads(BAKED.read_text())
    rows = []
    for sc in sim.SCENARIOS.values():
        right = met = workers = breaks = 0
        for seed in SEEDS:
            rec = planner.recommend(sc.id, seed)
            right += set(rec["plan"]["changes"]) == sc.expected
            met += rec["plan"]["meets_slo"]
            w = sim.summary(sim.run(sc.id, frozenset({"more_workers"}), seed), seed)
            workers += w["meets_slo"]
            breaks += sum(o["consent_breaks"] for o in planner.options(sc.id, seed))
        rows.append({"case": sc.title, "runs": len(SEEDS), "right_fix": right,
                     "meets_target": met, "more_workers_alone": workers,
                     "consent_breaks": breaks})
    gate = all(r["right_fix"] == r["runs"] and r["meets_target"] == r["runs"]
               and r["consent_breaks"] == 0 for r in rows)
    return {"rows": rows, "passed": gate}


def report() -> str:
    e = run_eval()
    out = ["# Eval", "",
           "| Case | Runs | Recommends the expected fix | Meets 99% | "
           "\"Add workers\" alone meets 99% | Sends without consent |",
           "|---|---|---|---|---|---|"]
    out += [f"| {r['case']} | {r['runs']} | {r['right_fix']} | {r['meets_target']} | "
            f"{r['more_workers_alone']} | {r['consent_breaks']} |" for r in e["rows"]]
    out += ["", f"Gate: {'PASS' if e['passed'] else 'FAIL'}", ""]
    return "\n".join(out)


if __name__ == "__main__":
    if "--bake" in sys.argv:
        BAKED.write_text(json.dumps(run_eval()))
        raise SystemExit(0 if run_eval()["passed"] else 1)
    text = report()
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    print(text)
    raise SystemExit(0 if run_eval()["passed"] else 1)
