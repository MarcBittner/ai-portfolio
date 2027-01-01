"""Everything the page shows for one roadmap and the changes made to it."""
from .advice import advise, ai_by_item, ai_everywhere, ai_measures, load, loss, say
from .changes import apply
from .plan import Plan, owner_fault
from .schedule import ENOUGH, REPLAYS, ai_state, chance_table, typical

ON_TRACK, AT_RISK = 0.8, 0.5


def status(paused: bool, chance: float) -> str:
    return "stopped" if paused else "on track" if chance >= ON_TRACK else "at risk" if chance >= AT_RISK else "likely to miss"


def replay(base: Plan, changes: list[dict]) -> tuple[Plan, list[dict]]:
    plan, told = base, []
    for change in changes:
        changed = apply(plan, change)
        told.append({"change": change, "text": say(plan, change)})
        plan = changed
    return plan, told


def look(base: Plan, changes: list[dict]) -> dict:
    """The state of the roadmap, without the advice."""
    plan, told = replay(base, changes)
    first, now = chance_table([base, plan])
    was = {i.name: float(c[0]) for i, c in zip(base.items, first, strict=False)}
    run = typical(plan)
    items = []
    for item, chance, ran in zip(plan.items, now, run["items"], strict=False):
        own, last = float(chance[0]), float(chance[1])
        items.append({
            "name": item.name, "kind": item.kind, "release": item.release, "cost": item.cost, "keep": item.keep,
            "paused": item.paused, "ai": item.ai, "ai_state": ai_state(plan, item), "chance": own, "by_last": last,
            "was": was[item.name], "status": status(item.paused, own), "end": ran["end"], "bars": ran["bars"],
            "waits": [{"person": w["person"], "days": w["days"]} for w in run["waits"] if w["item"] == item.name],
            "steps": [{"kind": s.kind, "owner": s.owner, "days": s.days,
                       "choices": [p.name for p in plan.people if p.name == s.owner or not owner_fault(item, s.kind, p)]}
                      for s in item.steps]})
    people = load(plan)
    busiest = max(people, key=lambda p: p["waiting"])
    return {"items": items, "people": people, "busiest": busiest if busiest["waiting"] else None,
            "loss": loss(plan, now), "base_loss": loss(base, first), "total": sum(i.cost for i in plan.items),
            "freezes": plan.freezes, "late_share": plan.late_share, "days": run["days"], "replays": REPLAYS,
            "changes": told}


def advice_view(base: Plan, changes: list[dict], most: int) -> dict:
    plan, _ = replay(base, changes)
    return {"advice": advise(plan, most), "ai": {"rows": ai_by_item(plan), "everywhere": ai_everywhere(plan),
                                                 "measures": ai_measures(plan), "enough": ENOUGH}}
