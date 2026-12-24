"""The plan in words: what to do with each proposal, why, and what the other choices would cost."""
from __future__ import annotations

import math

from .planner import (
    Plan,
    biggest_first,
    cost,
    free_hours,
    hire_values,
    margin,
    price_for_floor,
    recommend,
    repairs,
    shortage,
    sign_anyway,
    solve,
    windows,
)
from .practice import WEEKS, Practice, Proposal


def _short(p: Practice, starts: dict[str, int]) -> dict | None:
    """The worst week of the first role that runs out."""
    for role, weeks in shortage(p, starts).items():
        if max(weeks) > 1e-6:
            w = weeks.index(max(weeks))
            return {"role": role, "week": w + 1, "hours": round(max(weeks))}
    return None


def _why_this_week(p: Practice, d: Proposal, plan: Plan) -> str:
    start = plan.starts[d.name]
    if start == d.earliest:
        return "Starts in the first week the client offers."
    early = {**plan.starts, d.name: d.earliest}
    miss = _short(p, early)
    if miss:
        return (f"Not in week {d.earliest}: with the rest of this plan, the role {miss['role']} would be {miss['hours']} hours "
                f"short in week {miss['week']}.")
    more = solve(p, early).contractor_cost - plan.contractor_cost
    return f"A start in week {d.earliest} would cost ${more:,.0f} more for contractors." if more > 0 else \
        f"Week {d.earliest} would fit too{' and brings the same' if more == 0 else ''}."


def _deal(p: Practice, d: Proposal, plan: Plan | None) -> dict:
    out = {"name": d.name, "fee": d.fee, "margin": round(margin(p, d) * 100, 1), "cost": round(cost(p, d)), "start": None,
           "price": price_for_floor(p, d)}
    if d.signed:
        return {**out, "decision": "signed", "start": d.signed, "reason": f"Signed. Runs from week {d.signed} to "
                                                                          f"{d.signed + d.weeks - 1}."}
    if plan and d.name in plan.starts:
        return {**out, "decision": "sign", "start": plan.starts[d.name], "reason": _why_this_week(p, d, plan)}
    if not windows(p, d):
        if margin(p, d) * 100 < p.margin_floor:
            left = math.floor(margin(p, d) * 1000) / 10
            return {**out, "decision": "reprice", "reason": f"Leaves {left}% at full cost, below the floor of "
                    f"{p.margin_floor:g}%. A fee of ${out['price']:,} would pass the floor."}
        return {**out, "decision": "hold", "reason": f"Cannot end inside the {WEEKS} weeks of this plan."}
    held = {x.name: x.signed for x in p.proposals if x.signed}
    misses = [_short(p, {**held, d.name: s}) for s in windows(p, d)]
    if all(misses):
        m = min(misses, key=lambda m: m["hours"])
        return {**out, "decision": "hold", "reason": f"Does not fit beside the work you already have. At best the role "
                f"{m['role']} is {m['hours']} hours short in week {m['week']}."}
    alone = [solve(p, {**held, d.name: s}) for s in windows(p, d)]
    spent = min(x.contractor_cost for x in alone if x) - solve(p, held).contractor_cost
    if spent > d.fee:
        return {**out, "decision": "hold", "reason": f"Needs contractors for ${spent:,.0f}, more than its fee."}
    return {**out, "decision": "hold", "reason": "Fits on its own, but takes hours from deals that bring more together."}


def advise(p: Practice) -> dict:
    plan = recommend(p)
    signed = {d.name: d.signed for d in p.proposals if d.signed}
    naive = biggest_first(p)
    starts = plan.starts if plan else signed
    use = {r.name: [sum(d.hours.get(r.name, 0) / d.weeks for d in p.proposals
                        if d.name in starts and starts[d.name] <= w + 1 < starts[d.name] + d.weeks) for w in range(WEEKS)]
           for r in p.roles}
    left = {r: [round(f - u) for f, u in zip(free, use[r], strict=True)] for r, free in free_hours(p).items()}
    return {
        "fits": plan is not None, "proven": plan.proven if plan else True,
        "deals": [_deal(p, d, plan) for d in p.proposals],
        "contribution": round(plan.contribution) if plan else None, "fees": plan.fees if plan else None,
        "contractor_cost": round(plan.contractor_cost) if plan else None,
        "contractor_hours": plan.contractor_hours if plan else {},
        "biggest_first": {"names": list(naive.starts), "contribution": round(naive.contribution)} if naive else None,
        "left": left,
        "short": [] if plan else _shorts(p, signed),
        "repairs": [] if plan else repairs(p),
    }


def _shorts(p: Practice, starts: dict[str, int]) -> list[dict]:
    out = []
    for role, weeks in shortage(p, starts).items():
        bad = [i + 1 for i, h in enumerate(weeks) if h > 1e-6]
        if bad:
            out.append({"role": role, "from": bad[0], "to": bad[-1], "hours": round(max(weeks))})
    return out


def alternatives(p: Practice) -> dict:
    plan = recommend(p)
    if plan is None:
        return {"anyway": {}, "hires": []}
    if not plan.proven:
        # A difference from a plan that may not be the best says nothing, so the long search for it is not started.
        return {"anyway": {d.name: {"proven": False} for d in p.proposals if d.name not in plan.starts},
                "hires": [{"role": r.name, "salary": round(r.hours * r.cost * WEEKS), "proven": False} for r in p.roles]}
    anyway = {}
    for d in p.proposals:
        if d.name in plan.starts:
            continue
        other = sign_anyway(p, d.name)
        anyway[d.name] = other and {
            "proven": plan.proven and other.proven, "start": other.starts[d.name],
            "change": round(other.contribution - plan.contribution),
            "drops": [n for n in plan.starts if n not in other.starts],
            "adds": [n for n in other.starts if n not in plan.starts and n != d.name],
            "moves": [n for n, s in plan.starts.items() if n in other.starts and other.starts[n] != s]}
    return {"anyway": anyway, "hires": hire_values(p)}
