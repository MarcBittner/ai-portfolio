"""Eval over generated tenant mixes. Labels come from the simulator and from a feasibility check that
does not use the planner's search: the planner may not claim a tenant is inside target when a simulated
run says otherwise, and may not give up when per-tenant quotas fit in the budget."""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from pathlib import Path

from .data import eval_scenario
from .model import TIERS, min_workers, simulate
from .planner import plan

RUNS = 120
SEED = 20261208
FLOORS = {"false_pass_rate": 0.02, "feasible_solved_rate": 0.99, "budget_respected_rate": 1.0}


def _strategy_class(s: str) -> str:
    return "degraded" if s.startswith("degraded") else s.split(" to ")[0].split(", burst")[0].replace("scale the shared pool", "scale shared pool")


def run(runs: int = RUNS, seed: int = SEED) -> dict:
    rng = random.Random(seed)
    by: dict[str, Counter] = defaultdict(Counter)
    claims = false_pass = feasible = feasible_solved = within = fixed = broken = 0
    ratios: list[float] = []
    for i in range(runs):
        scn = eval_scenario(rng)
        ts = scn["tenants"]
        p = plan(ts, scn["workers"], scn["budget"])
        within += p["workers"] <= scn["budget"]
        needs = [min_workers(t) for t in ts]
        if all(n is not None for n in needs) and sum(needs) <= scn["budget"]:
            feasible += 1
            feasible_solved += not p["degraded"]
        broken += any(not r["ok"] for r in p["before"])
        fixed += any(not r["ok"] for r in p["before"]) and not p["degraded"]
        view = [{**t, "qps": p["cuts"].get(t["name"], t["qps"])} for t in ts]
        sim = simulate(view, p["layout"], seed=i, horizon_s=200, warmup_s=30)
        for r in p["rows"]:
            s = sim[r["name"]]
            if r["ok"] and not math.isnan(s):
                claims += 1
                false_pass += s > TIERS[r["tier"]]
                if r["p99_ms"] and s > 0:
                    ratios.append(r["p99_ms"] / s)
        by[_strategy_class(p["strategy"])]["runs"] += 1
        by[_strategy_class(p["strategy"])]["degraded"] += p["degraded"]
    ratios.sort()
    metrics = {"false_pass_rate": false_pass / max(claims, 1), "feasible_solved_rate": feasible_solved / max(feasible, 1),
               "budget_respected_rate": within / runs}
    gate = {k: (metrics[k] <= FLOORS[k] if k == "false_pass_rate" else metrics[k] >= FLOORS[k]) for k in FLOORS}
    return {"runs": runs, "claims": claims, "feasible": feasible, "broken_before": broken, "fixed_by_plan": fixed,
            "rows": [{"strategy": k, "runs": v["runs"], "degraded": v["degraded"]} for k, v in sorted(by.items())],
            "metrics": metrics, "floors": FLOORS, "gate": gate, "passed": all(gate.values()),
            "predicted_over_simulated": {"median": round(ratios[len(ratios) // 2], 2) if ratios else None,
                                         "min": round(ratios[0], 2) if ratios else None}}


def report(r: dict) -> str:
    lines = [f"# Eval ({r['runs']} generated tenant mixes)", "",
             f"{r['broken_before']} mixes already broke a p99 target on the current shared pool; the planner fixed {r['fixed_by_plan']} of them within budget.",
             f"{r['feasible']} mixes were feasible by quotas within budget (checked without the planner's search).", "",
             "| strategy chosen | runs | degraded |", "|---|---|---|"]
    lines += [f"| {x['strategy']} | {x['runs']} | {x['degraded']} |" for x in r["rows"]]
    lines += ["", "| metric | value | floor | gate |", "|---|---|---|---|"]
    lines += [f"| {k} | {v:.3f} | {'<=' if k == 'false_pass_rate' else '>='} {r['floors'][k]} | {'pass' if r['gate'][k] else 'FAIL'} |" for k, v in r["metrics"].items()]
    p = r["predicted_over_simulated"]
    lines += ["", f"False pass = the planner said a tenant is inside target, a {r['claims']}-claim simulated run said it was not. "
              f"Predicted p99 over simulated p99: median {p['median']}, minimum {p['min']} (above 1 means the formula is conservative)."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    res = run()
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(report(res))
    print(report(res))
    raise SystemExit(0 if res["passed"] else 1)
