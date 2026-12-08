"""The model proposes a pool policy; code parses it, bounds it, replays it and decides."""

import re

from kpool import sim, traces

SYSTEM = ("You tune a pool of per-user notebook kernels. Reply with exactly one line and nothing else, in this form: "
          "idle_ttl_min=<1-60> warm_pool=<0-10> mem_limit_mb=<256-4096>")


def build_prompt(trace: str) -> tuple[str, str]:
    today = sim.evaluate(trace, sim.Policy(**sim.TODAY))
    m = today["metrics"]
    return SYSTEM, (f"Workload: {traces.TRACES[trace]['blurb']} Peak spike of memory in one cell: up to 4096 MB. "
                    f"Current policy {sim.TODAY} costs ${m['cost_usd']} a day and fails: {'; '.join(today['violations'])}. "
                    "Goal: meet the targets (80% of starts under 5 s, under 2% OOM kills, few lost states, no waiting) at the lowest cost.")


def parse(text: str) -> dict | None:
    found = {k: re.search(rf"{k}\s*[=:]\s*(\d+)", text) for k in sim.Policy._fields}
    if not all(found.values()):
        return None
    return {k: int(v.group(1)) for k, v in found.items()}


def judge(trace: str, proposal: dict | None, source: str) -> dict:
    today = sim.evaluate(trace, sim.Policy(**sim.TODAY))
    best = sim.optimum(trace)
    out = {"source": source, "trace": trace, "today": today, "optimum": best}
    if proposal is None:
        return out | {"proposal": None, "verdict": "unparsable", "reason": "the reply did not contain all three settings"}
    p = sim.clamp(proposal)
    ev = sim.evaluate(trace, p)
    out |= {"proposal": proposal, "applied": p.d(), "clamped": p.d() != {k: int(v) for k, v in proposal.items()}, "replay": ev}
    cost, today_cost = ev["metrics"]["cost_usd"], today["metrics"]["cost_usd"]
    if not ev["meets_slo"]:
        out |= {"verdict": "rejected", "reason": "replay fails: " + "; ".join(ev["violations"])}
    elif today["meets_slo"] and cost >= today_cost:
        out |= {"verdict": "rejected", "reason": f"replay costs ${cost}, not below today's ${today_cost}"}
    else:
        gap = round(100 * (cost - best["metrics"]["cost_usd"]) / best["metrics"]["cost_usd"], 1)
        out |= {"verdict": "accepted", "gap_to_optimum_pct": gap,
                "reason": f"replay meets every target at ${cost} a day (today ${today_cost}); {gap}% above the best of {len(sim.GRID_TTL) * len(sim.GRID_WARM) * len(sim.GRID_MEM)} replayed policies"}
    return out
