"""Runs the sample week under a set of limits and holds the result against a rep lead's own judgement."""


from . import check, plan, reader, sample
from .world import Limits

NAMES = {"max_value": "Size of change", "max_cost": "Extra cost", "min_margin": "Margin", "min_notice": "Time to prep"}
REVIEW_MINUTES = 4  # reading a prepared plan and pressing a button
_week = None


def _read_week():
    global _week
    if _week is None:
        world = sample.seed()
        for r in world.requests:
            order = world.orders[r.order]
            r.reading = check.finish(reader.read(r.text, order), r.text, order)
        _week = world
    return _week


def _flat(c) -> tuple:
    if c.op == "dates":
        return ("dates", c.field, str(c.date))
    return (c.op, c.item, c.qty) + ((c.to_item, c.to_qty) if c.op == "swap" else ())


def replay(limits: Limits) -> dict:
    world = _read_week().model_copy(update={"limits": limits})
    rows = []
    for r in world.requests:
        p, truth = plan.make(world, r), sample.TRUTH[r.id]
        alone = p["verdict"] == "alone"
        spent = {"alone": 0, "approve": REVIEW_MINUTES, "ask": REVIEW_MINUTES}.get(p["verdict"], truth.minutes)
        rows.append({
            "id": r.id, "subject": r.subject, "show": world.orders[r.order].show, "verdict": p["verdict"],
            "held_by": [x["name"] for x in p["rules"] if not x["ok"]],
            "must_see": truth.must_see, "why": truth.why, "read_right": tuple(map(_flat, r.reading.changes))
            == truth.changes, "minutes": truth.minutes, "spent": spent, "mistake": alone and truth.must_see,
            "needless": p["verdict"] == "approve" and not truth.must_see,
            "needed": {x["limit"]: x["needed"] for x in p["rules"] if x["limit"]}})
    return {"rows": rows, "limits": limits.model_dump(), "alone": sum(x["verdict"] == "alone" for x in rows),
            "mistakes": sum(x["mistake"] for x in rows), "needless": sum(x["needless"] for x in rows),
            "read_right": sum(x["read_right"] for x in rows), "minutes": sum(x["minutes"] for x in rows),
            "spent": sum(x["spent"] for x in rows)}


def advise(limits: Limits) -> dict:
    """The one limit whose change helps most: first no mistakes, then the most time saved."""
    now = replay(limits)
    standard = Limits()
    best, best_key = None, (now["mistakes"], now["spent"], 0)
    for name in NAMES:
        values = {x["needed"][name] for x in now["rows"] if name in x["needed"]} | {getattr(standard, name)}
        for v in sorted(values):
            distance = abs(v - getattr(limits, name))
            if not distance or v < 0:
                continue
            tried = replay(limits.model_copy(update={name: v}))
            key = (tried["mistakes"], tried["spent"], distance)
            if key[:2] < best_key[:2] or (best and key < best_key):
                best, best_key = {"limit": name, "name": NAMES[name], "value": v, "was": getattr(limits, name),
                                  "mistakes": tried["mistakes"], "spent": tried["spent"],
                                  "alone": tried["alone"]}, key
    return now | {"advice": best}


