"""Every change a manager can make to the roadmap. One function applies them all, for a button, for the advice and for a
bad week."""
from .plan import PROTOTYPE, SUPPORT, VALIDATE, Item, Person, Plan, Step, owner_fault
from .schedule import ai_state

BACK_TO_VALIDATE = 3
MOST_SUPPORT = 3  # days a week; more than that and the person does no roadmap work worth planning


class Refused(ValueError):
    """The change breaks a rule of the team; the text says which."""


def _item(plan: Plan, change: dict) -> Item:
    found = next((i for i in plan.items if i.name == change.get("item")), None)
    if not found:
        raise Refused("That item is not on this roadmap any more.")
    return found


def _person(plan: Plan, name) -> Person:
    found = next((p for p in plan.people if p.name == name), None)
    if not found:
        raise Refused("That person is not in the team table.")
    return found


def _number(change: dict, key: str, low: float, high: float, what: str) -> float:
    value = change.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float) or not low <= value <= high:
        raise Refused(f"{what} must be a number from {low:,} to {high:,}.")
    return value


def apply(plan: Plan, change: dict) -> Plan:
    plan = plan.model_copy(deep=True)
    kind = change.get("type")
    if kind == "pause":
        item = _item(plan, change)
        if item.keep:
            raise Refused(f'"{item.name}" is protected. Take the protection off first if you mean it.')
        item.paused = True
    elif kind == "resume":
        _item(plan, change).paused = False
    elif kind == "top":
        item = _item(plan, change)
        plan.items.remove(item)
        plan.items.insert(0, item)
    elif kind == "ai":
        _item(plan, change).ai = change.get("on") is True
    elif kind == "keep":
        item = _item(plan, change)
        item.keep = change.get("on") is True
        if item.keep:
            item.paused = False
    elif kind == "cost":
        _item(plan, change).cost = _number(change, "cost", 0, 100_000, "The cost of a miss")
    elif kind == "hand":
        item, person = _item(plan, change), _person(plan, change.get("to"))
        step = next((s for s in item.steps if s.kind == change.get("step")), None)
        if not step:
            raise Refused(f'"{item.name}" has no such step.')
        fault = owner_fault(item, step.kind, person)
        if fault:
            raise Refused(fault)
        step.owner = person.name
    elif kind == "support":
        giver, taker = _person(plan, change.get("from")), _person(plan, change.get("to"))
        if giver is taker or giver.support < 1:
            raise Refused(f"{giver.name} has no full support day to hand over.")
        if SUPPORT not in taker.can:
            raise Refused(f"{taker.name} does not know the installed versions well enough for support.")
        if taker.support + 1 > min(MOST_SUPPORT, taker.days):
            raise Refused(f"{taker.name} would do more than {MOST_SUPPORT} support days a week.")
        giver.support -= 1
        taker.support += 1
    elif kind == "away":
        _person(plan, change.get("person")).away = int(_number(change, "days", 1, 60, "The days away"))
    elif kind == "fail":
        _send_back(plan, _item(plan, change), _number(change, "days", 1, 60, "The days of model work"))
    else:
        raise Refused("This change is not known.")
    return plan


def _send_back(plan: Plan, item: Item, days: float) -> None:
    check = next((s for s in item.steps if s.kind == VALIDATE), None)
    if not check:
        raise Refused(f'"{item.name}" has no validation step, so it cannot fail one.')
    check.days = max(check.days, BACK_TO_VALIDATE)
    rework = next((s for s in item.steps if s.kind == PROTOTYPE), None)
    if rework:
        rework.days += days
        return
    builder = next((p for p in plan.people if PROTOTYPE in p.can and p.name != check.owner), None)
    if not builder:
        raise Refused("Nobody else in the team can rework the model.")
    item.steps.insert(item.steps.index(check), Step(kind=PROTOTYPE, owner=builder.name, days=days))


def possible(plan: Plan) -> list[dict]:
    """Every single change the advice may try. AI is offered where enough finished work has measured it."""
    out: list[dict] = []
    for place, item in enumerate(plan.items):
        if item.paused:
            continue
        if not item.keep:
            out.append({"type": "pause", "item": item.name})
        if place:
            out.append({"type": "top", "item": item.name})
        if ai_state(plan, item) == "yes":
            out.append({"type": "ai", "item": item.name, "on": not item.ai})
        for step in item.steps:
            for person in plan.people:
                if step.days > 0 and person.name != step.owner and not owner_fault(item, step.kind, person):
                    out.append({"type": "hand", "item": item.name, "step": step.kind, "to": person.name})
    for giver in plan.people:
        for taker in plan.people:
            able = SUPPORT in taker.can and taker.support + 1 <= min(MOST_SUPPORT, taker.days)
            if giver is not taker and giver.support >= 1 and able:
                out.append({"type": "support", "from": giver.name, "to": taker.name})
    return out
