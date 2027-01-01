"""Which few changes save the most promises, found by replaying the whole roadmap with each of them."""

from itertools import zip_longest

import numpy as np

from .changes import Refused, apply, possible
from .plan import SUPPORT, Plan, is_check
from .schedule import ai_state, chance_table, horizon, measured, overruns, typical

WORTH_IT = 0.01  # a change has to save this share of all the money on the roadmap
BATCH = 40
MOVED = 0.10
WORK, FEWEST = 40_000, 40  # bounds the changes tried on a large roadmap, so that an answer takes seconds


def loss(plan: Plan, chance: np.ndarray) -> float:
    """Money lost on average: part of the cost for one release late, all of it for not shipping this quarter."""
    return float(sum(i.cost * ((1 - last) + plan.late_share * (last - own))
                     for i, (own, last) in zip(plan.items, chance, strict=False)))


def expected_loss(plan: Plan) -> float:
    return loss(plan, chance_table([plan])[0])


def losses(plans: list[Plan]) -> list[float]:
    out = []
    for at in range(0, len(plans), BATCH):
        part = plans[at:at + BATCH]
        out += [loss(p, c) for p, c in zip(part, chance_table(part), strict=True)]
    return out


def say(plan: Plan, change: dict) -> str:
    """The change as an order, in the words of the plan it is applied to."""
    kind, item = change["type"], change.get("item")
    if kind == "hand":
        owner = next(s.owner for i in plan.items if i.name == item for s in i.steps if s.kind == change["step"])
        return f"{change['step']} of {item}: {change['to']} instead of {owner}"
    return {
        "pause": f"Stop {item} for this quarter",
        "resume": f"Take up {item} again",
        "top": f"Put {item} at the top of the list",
        "ai": f"Write {item} {'with AI' if change.get('on') else 'by hand'}",
        "support": f"Move one support day a week from {change.get('from')} to {change.get('to')}",
        "away": f"{change.get('person')} is away for the next {change.get('days')} working days",
        "fail": f"{item} failed validation: {change.get('days')} more days of model work, then validate again",
        "cost": f"A miss of {item} now costs ${change.get('cost')}k",
        "keep": f"{item} is {'protected' if change.get('on') else 'no longer protected'}",
    }[kind]


def moved(plan: Plan, before: np.ndarray, after: np.ndarray) -> dict:
    rows = [{"item": i.name, "from": float(b[0]), "to": float(a[0])} for i, b, a in zip(plan.items, before, after, strict=False)]
    return {"up": [r for r in rows if r["to"] - r["from"] >= MOVED],
            "down": [r for r in rows if r["from"] - r["to"] >= MOVED]}


def by_name(plan: Plan, like: Plan, row: np.ndarray) -> np.ndarray:
    at = {i.name: n for n, i in enumerate(plan.items)}
    return np.array([row[at[i.name]] for i in like.items])


def advise(plan: Plan, most: int) -> dict:
    """Take the best single change, replay, take the next best, then drop each one the others made needless."""
    floor = max(1.0, WORTH_IT * sum(i.cost for i in plan.items))
    start = now = expected_loss(plan)
    at, chosen = plan, []
    while len(chosen) < most:
        options = shortlist(at)
        if not options:
            break
        results = losses([apply(at, c) for c in options])
        best = int(np.argmin(results))
        if now - results[best] < floor:
            break
        chosen.append(options[best])
        at, now = apply(at, options[best]), results[best]
    for change in list(chosen):
        rest = _replay(plan, [c for c in chosen if c is not change])
        if rest and expected_loss(rest) <= now:
            chosen.remove(change)
            now = expected_loss(rest)
    return {"before": start, "after": now, "steps": explain(plan, chosen)}


def _replay(plan: Plan, changes: list[dict]) -> Plan | None:
    try:
        for c in changes:
            plan = apply(plan, c)
    except Refused:
        return None
    return plan


def shortlist(plan: Plan) -> list[dict]:
    """All changes on a roadmap of ordinary size. On a large one a fixed number, the most telling of each sort in turn."""
    options = possible(plan)
    most = max(FEWEST, WORK // (len(plan.items) * horizon(plan)))
    if len(options) <= most:
        return options
    waiting: dict[str, int] = {}
    for w in typical(plan)["waits"]:
        waiting[w["person"]] = waiting.get(w["person"], 0) + w["days"]
    cost = {i.name: i.cost for i in plan.items}
    owner = {(i.name, s.kind): s.owner for i in plan.items for s in i.steps}
    first = {
        "hand": lambda c: -waiting.get(owner[c["item"], c["step"]], 0),
        "support": lambda c: -waiting.get(c["from"], 0),
        "pause": lambda c: cost[c["item"]],
        "top": lambda c: -cost[c["item"]],
        "ai": lambda c: -cost[c["item"]]}
    sorts = [sorted((c for c in options if c["type"] == kind), key=key) for kind, key in first.items()]
    turns = [c for turn in zip_longest(*sorts) for c in turn if c]
    return turns[:most]


def explain(plan: Plan, changes: list[dict]) -> list[dict]:
    plans = [plan]
    for c in changes:
        plans.append(apply(plans[-1], c))
    table = chance_table(plans)
    rows = [by_name(p, plan, table[n]) for n, p in enumerate(plans)]
    return [{"change": c, "text": say(plans[n], c), "before": loss(plan, rows[n]), "after": loss(plan, rows[n + 1]),
             **moved(plan, rows[n], rows[n + 1])} for n, c in enumerate(changes)]


def ai_by_item(plan: Plan) -> list[dict]:
    """For each item with code left to write: what AI saves in writing, adds in checking, and does to the releases."""
    rows, tried = [], []
    for item in plan.items:
        state = ai_state(plan, item)
        if state == "none" or item.paused:
            continue
        saved = added = 0.0
        slowest = None
        for step in item.steps:
            if step.days:
                gap = step.days * float(overruns(plan, step.kind, False).mean() - overruns(plan, step.kind, True).mean())
                if is_check(step.kind):
                    added -= gap
                    if slowest is None or -gap > slowest[0]:
                        slowest = (-gap, step.owner)
                else:
                    saved += gap
        row = {"item": item.name, "on": item.ai, "measured": state == "yes", "saved": saved, "added": added,
               "checker": slowest[1] if slowest else "", "gain": 0.0, "up": [], "down": []}
        rows.append(row)
        if row["measured"]:
            tried.append((row, apply(plan, {"type": "ai", "item": item.name, "on": not item.ai})))
    table = chance_table([plan, *(p for _, p in tried)])
    for (row, other), chance in zip(tried, table[1:], strict=True):
        # Always told as "by hand" to "with AI", also for an item that is written with AI now.
        hand, ai = (chance, table[0]) if row["on"] else (table[0], chance)
        row["gain"] = loss(other, hand) - loss(other, ai)
        row |= moved(plan, hand, ai)
    return rows


def ai_everywhere(plan: Plan) -> float | None:
    """Money at risk when every item that may use AI does, or None when nothing is measured."""
    names = [i.name for i in plan.items if not i.paused and ai_state(plan, i) == "yes"]
    for name in names:
        plan = apply(plan, {"type": "ai", "item": name, "on": True})
    return expected_loss(plan) if names else None


def ai_measures(plan: Plan) -> list[dict]:
    kinds = list(dict.fromkeys(d.step for d in plan.history))
    out = []
    for kind in kinds:
        hand, ai = measured(plan, kind, False), measured(plan, kind, True)
        out.append({"step": kind, "checking": is_check(kind), "hand": len(hand), "ai": len(ai),
                    "hand_pace": float(hand.mean()) if len(hand) else None,
                    "ai_pace": float(ai.mean()) if len(ai) else None})
    return out


def load(plan: Plan) -> list[dict]:
    """Days asked of each person before the last freeze against the days they have, and who waits for them."""
    waits: dict[str, dict] = {}
    for w in typical(plan)["waits"]:
        waits.setdefault(w["person"], {})[w["item"]] = w["days"]
    out = []
    for p in plan.people:
        asked = sum(s.days * float(overruns(plan, s.kind, i.ai).mean())
                    for i in plan.items if not i.paused for s in i.steps if s.owner == p.name)
        has = max(0, plan.freezes[1] * 5 - p.away) * p.pace
        held = waits.get(p.name, {})
        out.append({"name": p.name, "craft": p.craft, "support": p.support, "helps": SUPPORT in p.can, "away": p.away,
                    "asked": asked, "has": has, "waiting": sum(held.values()),
                    "items": sorted(held, key=held.get, reverse=True)})
    return out
