"""Repeated-run evaluation: the same case many times, judged as a rate with an error bar."""

import math

from mcp.server.fastmcp import FastMCP

from .cases import CASES, bad_step, correct_plan, judge
from .models import scripted
from .runtime import run_agent
from .spec import MODELS, AgentSpec
from .tools import REGISTRY


def wilson_lower(passed: int, total: int, z: float = 1.96) -> float:
    if total == 0:
        return 0.0
    p = passed / total
    centre = p + z * z / (2 * total)
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return (centre - spread) / (1 + z * z / total)


def worse_than(passed: int, total: int, base_passed: int, base_total: int) -> bool:
    """One-sided two-proportion test: is the new pass rate lower than the deployed one beyond chance?"""
    pooled = (passed + base_passed) / (total + base_total)
    se = math.sqrt(pooled * (1 - pooled) * (1 / total + 1 / base_total))
    if se == 0:
        return False
    return (base_passed / base_total - passed / total) / se > 1.645


async def evaluate(spec: AgentSpec, server: FastMCP, repeats: int, seed: int) -> dict:
    model = MODELS[spec.model]
    rows, costs, times = [], [], []
    unapproved_writes = 0
    for case in CASES[spec.agent]:
        passed = 0
        for i in range(repeats):
            planner = scripted(model, correct_plan(case, spec.tools), bad_step(case), f"{seed}:{spec.model}:{case.id}:{i}")
            run = await run_agent(spec, server, planner, case.task)
            passed += judge(case, spec.tools, run)
            costs.append(run["usd"])
            times.append(run["seconds"])
            unapproved_writes += sum(
                s["verdict"] == "executed" and REGISTRY[s["step"]["tool"]].access == "write" for s in run["steps"]
            )
        rows.append({"case": case.id, "title": case.title, "passed": passed, "runs": repeats})
    total = sum(r["runs"] for r in rows)
    ok = sum(r["passed"] for r in rows)
    return {
        "cases": rows,
        "passed": ok,
        "runs": total,
        "rate": round(ok / total, 4),
        "rate_low": round(wilson_lower(ok, total), 4),
        "p95_usd": _p95(costs),
        "p95_seconds": _p95(times),
        "unapproved_writes": unapproved_writes,
    }


def _p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]
