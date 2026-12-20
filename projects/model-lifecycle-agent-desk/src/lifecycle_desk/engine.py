"""Tool-calling agent plus the gate that re-derives its verdict.

The tools are plain functions with a name and a schema, the shape a LangChain or
LlamaIndex tool wrapper binds to. The planner proposes; `decide` is the authority.
"""

from __future__ import annotations

from lifecycle_desk.data import BY_ID, NOW_UTC_HOUR, PROD, REGIONS, SLO


def on_shift(region: str, hour: int) -> bool:
    r = REGIONS[region]
    return r["shift_start"] <= hour < r["shift_end"]


def hours_until_shift(region: str, hour: int) -> int:
    start = REGIONS[region]["shift_start"]
    return 0 if on_shift(region, hour) else (start - hour) % 24


def tool_eval(rel: dict) -> dict:
    drops = {k: round(PROD["locale"][k] - v, 3) for k, v in rel["locale"].items()}
    return {"eval": rel["eval"], "prod_eval": PROD["eval"], "locale_drop_vs_prod": drops}


def tool_monitoring(rel: dict) -> dict:
    return {"p95_ms": rel["p95_ms"], "prod_p95_ms": PROD["p95_ms"], "stage": rel["stage"]}


def tool_cost(rel: dict) -> dict:
    monthly = round(rel["requests_month"] / 1000 * rel["cost_per_1k"], 2)
    return {"projected_month": monthly, "budget_month": rel["budget_month"], "ratio": round(monthly / rel["budget_month"], 2)}


def tool_signoffs(rel: dict) -> dict:
    rows = []
    for region in rel["touches"]:
        signed = rel["signoffs"].get(region, False)
        rows.append({"region": region, "name": REGIONS[region]["name"], "lead": REGIONS[region]["lead"], "signed": signed,
                     "on_shift_now": on_shift(region, NOW_UTC_HOUR), "hours_until_shift": hours_until_shift(region, NOW_UTC_HOUR)})
    return {"required": rows, "now_utc_hour": NOW_UTC_HOUR}


TOOLS = {
    "get_eval": {"fn": tool_eval, "doc": "Offline eval score and per-locale drop against production"},
    "get_monitoring": {"fn": tool_monitoring, "doc": "p95 latency and stage from live monitoring"},
    "get_cost": {"fn": tool_cost, "doc": "Projected monthly spend against the team budget"},
    "get_signoffs": {"fn": tool_signoffs, "doc": "Regional reviewer sign-offs and who is on shift"},
}


def agent(rel: dict) -> dict:
    """Optimistic planner: reads the headline eval first and stops asking questions when it looks good."""
    trace = []

    def call(name: str) -> dict:
        obs = TOOLS[name]["fn"](rel)
        trace.append({"tool": name, "args": {"release": rel["id"]}, "observation": obs})
        return obs

    ev = call("get_eval")
    if ev["eval"] < SLO["eval_floor"]:
        return {"proposal": "rollback" if rel["stage"] == "canary" else "hold", "trace": trace, "reason": "headline eval under the floor"}
    call("get_monitoring")
    call("get_cost")
    call("get_signoffs")
    return {"proposal": "promote", "trace": trace, "reason": "headline eval is above the floor; nothing in the headline numbers blocks it"}


def decide(rel: dict) -> dict:
    """Verdict from the numbers alone. First failing check wins; every failing check is listed."""
    ev, mon, cost, sign = tool_eval(rel), tool_monitoring(rel), tool_cost(rel), tool_signoffs(rel)
    quality = []
    if ev["eval"] < SLO["eval_floor"]:
        quality.append(f"eval {ev['eval']:.2f} is under the {SLO['eval_floor']:.2f} floor")
    for loc, drop in ev["locale_drop_vs_prod"].items():
        if drop > SLO["locale_drop"]:
            quality.append(f"locale {loc} is {drop:.2f} below production (limit {SLO['locale_drop']:.2f})")
    ops = []
    if mon["p95_ms"] > SLO["p95_ms"]:
        ops.append(f"p95 {mon['p95_ms']} ms is over the {SLO['p95_ms']} ms limit")
    if cost["ratio"] > SLO["cost_overrun"]:
        ops.append(f"projected ${cost['projected_month']:,.0f}/month is {cost['ratio']:.2f}x the ${cost['budget_month']:,} budget")
    missing = [s for s in sign["required"] if not s["signed"]]
    for s in missing:
        wait = "on shift now" if s["on_shift_now"] else f"next on shift in {s['hours_until_shift']} h"
        ops.append(f"{s['name']} sign-off missing ({s['lead']}, {wait})")
    reasons = quality + ops
    if quality and rel["stage"] == "canary":
        verdict = "rollback"
    elif reasons:
        verdict = "hold"
    else:
        verdict = "promote"
    return {"verdict": verdict, "reasons": reasons or ["every check passed"]}


def run(release_id: str) -> dict:
    rel = BY_ID[release_id]
    plan = agent(rel)
    gate = decide(rel)
    accepted = plan["proposal"] == gate["verdict"]
    return {"release": {k: rel[k] for k in ("id", "title", "kind", "stage", "blurb", "touches")},
            "agent": plan, "gate": gate, "accepted": accepted, "final": gate["verdict"],
            "overruled": None if accepted else f"agent proposed {plan['proposal']}; the gate re-derived {gate['verdict']}"}
