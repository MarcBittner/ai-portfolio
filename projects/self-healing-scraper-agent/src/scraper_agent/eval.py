"""Offline eval: does the agent detect and heal each layout change? No model, no network."""

from __future__ import annotations

import json
import sys

from . import target
from .agent import Memory, Run, agent
from .extract import run_spec, validate


def _run(goal: str, variant: str, mem: Memory) -> dict:
    events = list(agent(Run(goal, variant, mem)))
    return events[-1]


def evaluate() -> dict:
    cases = []
    for goal in target.GOALS:
        mem = Memory()
        base = _run(goal, "base", mem)
        stale = mem.cache[goal]["spec"]
        warm = _run(goal, "base", mem)
        for variant in target.VARIANTS:
            html = target.render(goal, variant, "Mozilla/5.0")[1]
            kinds = target.GOALS[goal]["fields"]
            stale_res = run_spec(html, stale, kinds)
            detected = bool(validate(stale_res, goal, target.truth(goal)))
            m2 = Memory(cache={goal: dict(mem.cache[goal])}, history={goal: target.truth(goal)})
            healed = _run(goal, variant, m2)
            cases.append({"goal": goal, "variant": variant, "stale_detected": detected,
                          "healed_exact": bool(healed["matches_truth"]),
                          "steps": healed["metrics"]["steps"],
                          "cold_steps": base["metrics"]["steps"], "warm_steps": warm["metrics"]["steps"]})
    mutated = [c for c in cases if c["variant"] != "base"]
    base_cases = [c for c in cases if c["variant"] == "base"]
    summary = {
        "cases": len(cases),
        "detection_recall": sum(c["stale_detected"] for c in mutated) / len(mutated),
        "false_alarms": sum(c["stale_detected"] for c in base_cases),
        "healed_exact": sum(c["healed_exact"] for c in cases) / len(cases),
        "warm_fewer_steps": all(c["warm_steps"] < c["cold_steps"] for c in cases),
    }
    summary["gate"] = (summary["detection_recall"] == 1.0 and summary["false_alarms"] == 0
                       and summary["healed_exact"] == 1.0 and summary["warm_fewer_steps"])
    return {"summary": summary, "cases": cases}


if __name__ == "__main__":
    out = evaluate()
    print(json.dumps(out["summary"], indent=2))
    for c in out["cases"]:
        print(f"{c['goal']:9} {c['variant']:13} detected={c['stale_detected']!s:5} "
              f"healed={c['healed_exact']!s:5} steps={c['steps']}")
    sys.exit(0 if out["summary"]["gate"] else 1)
