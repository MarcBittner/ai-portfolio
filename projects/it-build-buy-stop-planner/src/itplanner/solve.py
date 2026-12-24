"""Chooses build, buy, stop or not now for every request at once, exactly, as a mixed-integer programme (SciPy with HiGHS)."""
from collections import defaultdict

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_array

from .model import PLAN_MONTHS, SKILLS, Inputs, Item, Option, capacity, spend, starts, value

MONTHS = range(1, PLAN_MONTHS + 1)
HOUR_SHORT, DOLLAR_SHORT = 1e5, 1e2
Way = tuple[Option, int] | None


class TooSlow(RuntimeError):
    """No plan was found within the time limit."""


def draw(item: Item, way: Way, skill: str, month: int) -> float:
    """Project and upkeep hours of one choice in one month, against today's upkeep."""
    today = item.today.upkeep.get(skill, 0)
    if way is None:
        return today
    option, start = way
    live = start + option.months
    if month >= live:
        return option.upkeep.get(skill, 0)
    return today + (option.effort.get(skill, 0) / option.months if month >= start else 0)


def ways(inputs: Inputs, item: Item) -> list[Way]:
    made: list[Way] = [(o, s) for o in item.options for s in starts(item, o)]
    return made if item.due else [*made, None]


def _search(inputs: Inputs, choices: dict[str, list[Way]], elastic: bool, seconds: float):
    cols = [(item, way) for item in inputs.items for way in choices[item.id]]
    n = len(cols)
    cells = [(k, m) for k in SKILLS for m in MONTHS]
    hire_at, short_at = n, n + len(cells)
    size = n + 2 * len(cells) + 1
    cost = np.zeros(size)
    upper = np.ones(size)
    # The small second term settles ties: the earlier start wins.
    cost[:n] = [0 if w is None else -value(inputs, i, *w) + 0.01 * w[1] for i, w in cols]
    cost[hire_at:short_at] = inputs.contractor_rate
    upper[hire_at:short_at] = inputs.contractor_hours if inputs.contractor else 0
    cost[short_at:-1], cost[-1] = HOUR_SHORT, DOLLAR_SHORT
    upper[short_at:] = np.inf if elastic else 0

    rows, at, data, low, high = [], [], [], [], []

    def add(entries, lo, hi):
        for col, v in entries:
            if v:
                rows.append(len(low))
                at.append(col)
                data.append(v)
        low.append(lo)
        high.append(hi)

    by_item = defaultdict(list)
    for c, (item, way) in enumerate(cols):
        by_item[item.id].append((c, way))
    for item in inputs.items:
        add([(c, 1) for c, _ in by_item[item.id]], 1, 1)
        if item.needs:
            for month in MONTHS:
                mine = [(c, 1) for c, w in by_item[item.id] if w and w[1] == month]
                ready = [(c, -1) for c, w in by_item[item.needs] if w and w[1] + w[0].months <= month]
                if mine:
                    add(mine + ready, -np.inf, 0)
    room = capacity(inputs)
    for x, (skill, month) in enumerate(cells):
        used = [(c, draw(i, w, skill, month)) for c, (i, w) in enumerate(cols)]
        add([*used, (hire_at + x, -1), (short_at + x, -1)], -np.inf, room[skill][month - 1])
    paid = [(c, spend(i, *w)) for c, (i, w) in enumerate(cols) if w]
    add([*paid, *((hire_at + x, inputs.contractor_rate) for x in range(len(cells))), (size - 1, -1)], -np.inf, inputs.budget)

    whole = np.zeros(size)
    whole[:n] = 1
    found = milp(cost, integrality=whole, bounds=Bounds(np.zeros(size), upper),
                 constraints=LinearConstraint(coo_array((data, (rows, at)), shape=(len(low), size)).tocsr(), low, high),
                 options={"time_limit": seconds, "mip_rel_gap": 0})
    if found.x is None:
        if found.status == 1:
            raise TooSlow
        return None
    picked = {i.id: w for (i, w), x in zip(cols, found.x[:n], strict=True) if x > 0.5}
    hired = {cell: h for cell, h in zip(cells, found.x[hire_at:short_at], strict=True) if h > 1e-6}
    short = [{"skill": k, "month": m, "hours": round(float(h), 1)}
             for (k, m), h in zip(cells, found.x[short_at:-1], strict=True) if h > 0.05]
    return picked, hired, short, max(0.0, round(float(found.x[-1]), 2)), found.status == 0


def earliest_live(inputs: Inputs, choices: dict[str, list[Way]]) -> dict[str, float]:
    """First month each request can be live, counting what it needs first. Infinite when there is no way."""
    by_id = {i.id: i for i in inputs.items}
    known: dict[str, float] = {}

    def live(id: str) -> float:
        if id not in known:
            ready = live(by_id[id].needs) if by_id[id].needs else 0
            known[id] = min((w[1] + w[0].months for w in choices[id] if w and w[1] >= ready), default=np.inf)
        return known[id]

    return {i.id: live(i.id) for i in inputs.items}


def _only_what_must_be(inputs: Inputs, choices: dict[str, list[Way]], impossible: list[str]) -> dict[str, list[Way]]:
    """The choices left when no plan fits: duties, what they need first, and stops that pay. New requests wait."""
    by_id = {i.id: i for i in inputs.items}
    must = set()
    for i in inputs.items:
        at = i.id if None not in choices[i.id] and i.id not in impossible else ""
        while at:
            must.add(at)
            at = by_id[at].needs
    only = {}
    for i in inputs.items:
        mine = choices[i.id]
        if i.id in impossible:
            only[i.id] = [None]
        elif i.id in must:
            only[i.id] = mine
        else:
            only[i.id] = [w for w in mine if w is None or w[0].kind == "stop" and value(inputs, i, *w) >= 0]
    return only


def solve(inputs: Inputs, forced: dict[str, list[Way]] | None = None, seconds: float = 6) -> dict:
    choices = {i.id: ways(inputs, i) for i in inputs.items}
    choices.update(forced or {})
    first = earliest_live(inputs, choices)
    impossible = [i.id for i in inputs.items if None not in choices[i.id] and first[i.id] == np.inf]
    found = None if impossible else _search(inputs, choices, False, seconds)
    fits = found is not None
    if not fits:
        # No plan holds what must be done. Show what is short with new requests on hold.
        only = _only_what_must_be(inputs, choices, impossible)
        found = _search(inputs, only, True, seconds)
    if found is None:
        raise TooSlow
    picked, hired, short, money_short, proven = found
    return {**describe(inputs, picked, hired, fits, short, money_short, impossible), "proven_best": proven}


def describe(inputs, picked, hired, fits, short, money_short, impossible) -> dict:
    room = capacity(inputs)
    months = []
    left = {}
    for skill in SKILLS:
        for month in MONTHS:
            used = sum(draw(i, picked[i.id], skill, month) for i in inputs.items)
            extra = hired.get((skill, month), 0)
            left[skill, month] = room[skill][month - 1] + extra - used
            months.append({"skill": skill, "month": month, "room": round(room[skill][month - 1], 1),
                           "used": round(used, 1), "contractor": round(extra, 1)})
    bill = sum(hired.values()) * inputs.contractor_rate
    money = sum(spend(i, *w) for i in inputs.items if (w := picked[i.id])) + bill
    worth = sum(value(inputs, i, *w) for i in inputs.items if (w := picked[i.id])) - bill
    choices = []
    for item in inputs.items:
        way = picked[item.id]
        live = way[1] + way[0].months if way else None
        gain = way[0].hours_back - item.today.hours_back if way else 0
        choices.append({
            "id": item.id, "title": item.title, "asked_by": item.asked_by, "due": item.due, "running": is_running(item),
            "kind": way[0].kind if way else "keep" if is_running(item) else "wait",
            "start": way[1] if way else None, "live": live, "hours_gained": gain,
            "value": round(value(inputs, item, *way)) if way else 0,
            "spend": round(spend(item, *way)) if way else 0,
            "reason": _why(inputs, item, way, picked, left, hired, inputs.budget - money, fits, item.id in impossible),
        })
    return {
        "fits": fits, "impossible": impossible, "shortages": short, "money_short": money_short, "value": round(worth),
        "spend": round(money), "contractor_cost": round(bill), "months": months, "choices": choices,
        "hours_back_at_end": round(sum(c["hours_gained"] for c in choices)),
    }


def hrs(n: float) -> str:
    return f"{n:,.0f}" if n >= 0.5 else "under 1"


def is_running(item: Item) -> bool:
    t = item.today
    return bool(t.monthly or t.hours_back or any(t.upkeep.values()))


def _why(inputs, item, way, picked, left, hired, money_left, fits, impossible) -> str:
    if way:
        option, start = way
        live = start + option.months
        if item.due:
            return f"Duty, due by the start of month {item.due}. This plan has it live in month {live}."
        gain = option.hours_back - item.today.hours_back
        freed = sum(item.today.upkeep.values()) - sum(option.upkeep.values())
        parts = []
        if gain:
            parts.append(f"gives staff {gain:,.0f} hours a month back" if gain > 0 else f"costs staff {-gain:,.0f} hours a month")
        if freed > 0:
            parts.append(f"frees {freed:,.0f} IT hours a month")
        saved = item.today.monthly - option.monthly
        if saved > 0:
            parts.append(f"saves ${saved:,.0f} a month")
        text = ", ".join(parts) or "changes nothing for staff"
        worth = value(inputs, item, option, start)
        end = f"Worth ${worth:,.0f} in twelve months." if worth >= 0 else f"Costs ${-worth:,.0f} in twelve months, but makes room for the rest."
        return f"From month {live} it {text}. {end}"
    if impossible:
        return "Duty with no way to make its date: " + (blocked(item, inputs) or "what it needs first is not in this plan.")
    everything = [w for w in ways(inputs, item) if w]
    if not everything:
        return blocked(item, inputs)
    if not fits:
        return "On hold until the fixed dates can be kept."
    best = max(value(inputs, item, *w) for w in everything)
    if best <= 0:
        verb = "Changing it" if is_running(item) else "Even the best option"
        return f"{verb} would lose ${-best:,.0f} in twelve months."
    if item.needs:
        other = next(i for i in inputs.items if i.id == item.needs)
        ready = picked[other.id]
        if ready is None:
            return f"Needs “{other.title}” first, and that is not in this plan."
        everything = [w for w in everything if w[1] >= ready[1] + ready[0].months]
        if not everything:
            return f"Needs “{other.title}” first. After that it cannot be finished within {PLAN_MONTHS} months."
    useful = [w for w in everything if value(inputs, item, *w) > 0]
    if not useful:
        return "By the time it could start, it would cost more than it gives back."

    def beyond(w: Way) -> tuple[float, str, float]:
        """Hours that nobody has in the tightest month, their skill, and the contractor hours this way would add."""
        worst, short_of, extra = -np.inf, "", 0.0
        for k in SKILLS:
            for m in MONTHS:
                have = hired.get((k, m), 0)
                add = max(draw(item, w, k, m) - draw(item, None, k, m) - left[k, m], -have)
                spare = inputs.contractor_hours - have if inputs.contractor else 0
                if add - spare > worst:
                    worst, short_of = add - spare, k
                extra += add
        return worst, short_of, extra

    options = [(w, *beyond(w)) for w in useful]
    _, hours, skill, _ = min(options, key=lambda o: o[1])
    if hours > 0.05:
        helped = ", even with a contractor" if inputs.contractor else ""
        return f"Even at its best start it is {hrs(hours)} {skill} hours short in the tightest month{helped}."
    # Each way the hours allow: what it brings, what the contractor would cost for it, and the money it needs in all.
    priced = [(value(inputs, item, *w), extra * inputs.contractor_rate, spend(item, *w), extra) for w, gap, _, extra in options if gap <= 0.05]
    paying = [p for p in priced if p[0] > p[1]]
    if not paying:
        gain, bill, _, _ = max(priced, key=lambda p: p[0] - p[1])
        return f"It is worth ${gain:,.0f} in twelve months, but the contractor hours for it would cost ${bill:,.0f}."
    _, bill, price, extra = min(paying, key=lambda p: p[1] + p[2])
    dollars = price + bill - money_left
    if dollars > 0:
        with_help = f" with the {extra:,.0f} contractor hours it needs" if extra > 0.5 else ""
        return f"It is ${dollars:,.0f} over the budget{with_help}."
    return "It would fit. The search stopped before it reached this plan."


def blocked(item: Item, inputs: Inputs) -> str:
    """Why no option can be taken whatever the team has, or empty when one can."""
    unsigned = [o for o in item.options if o.health_data and item.agreement is None]
    if len(unsigned) == len(item.options):
        return "The vendor would see health records and has not signed the health-data agreement."
    every = [w for w in ways(inputs, item) if w]
    if every and item.needs:
        other = next(i for i in inputs.items if i.id == item.needs)
        ready = earliest_live(inputs, {i.id: ways(inputs, i) for i in inputs.items})[other.id]
        if any(w[1] >= ready for w in every):
            return ""
        return f"Needs “{other.title}” first, and there is not enough time after that."
    if every:
        return ""
    if item.due:
        return f"No option can be live by the start of month {item.due}."
    return f"No option can be finished within {PLAN_MONTHS} months."


def _short(choice: dict) -> str:
    if choice["kind"] in ("wait", "keep"):
        return "not now" if choice["kind"] == "wait" else "keep as it is"
    return f"{choice['kind']}, live in month {choice['live']}" if choice["kind"] != "stop" else f"stop, gone in month {choice['live']}"


def compare(inputs: Inputs, item_id: str, seconds: float = 3) -> list[dict]:
    """Every way to handle one item, each with the best plan around it, against the best plan overall."""
    item = next(i for i in inputs.items if i.id == item_id)
    base = solve(inputs, seconds=seconds)
    now = next(c for c in base["choices"] if c["id"] == item_id)
    out = []
    kinds = [(o.kind, o) for o in item.options]
    if not item.due:
        kinds.append(("keep" if is_running(item) else "wait", None))
    for kind, option in kinds:
        row = {"kind": kind, "current": now["kind"] == kind, "blocked": "", "difference": 0, "changes": [], "live": None,
               "proven_best": base["proven_best"]}
        out.append(row)
        allowed: list[Way] = [(option, s) for s in starts(item, option)] if option else [None]
        if option:
            single = Item(**{**item.model_dump(), "options": [option.model_dump()]})
            row["blocked"] = blocked(single, inputs.model_copy(update={"items": [single if i.id == item_id else i for i in inputs.items]}))
        if row["blocked"]:
            continue
        if row["current"]:
            row["live"] = now["live"]
            continue
        other = solve(inputs, {item_id: allowed}, seconds)
        if not other["fits"]:
            row["blocked"] = _shortage(other) or "With this choice a fixed date can no longer be kept."
            continue
        row["proven_best"] = base["proven_best"] and other["proven_best"]
        row["live"] = next(c["live"] for c in other["choices"] if c["id"] == item_id)
        row["difference"] = other["value"] - base["value"]
        row["changes"] = [{"title": a["title"], "was": _short(a), "now": _short(b)}
                          for a, b in zip(base["choices"], other["choices"], strict=True)
                          if a["id"] != item_id and _short(a) != _short(b)]
    return out


def _shortage(plan: dict) -> str:
    if plan["shortages"]:
        worst = max(plan["shortages"], key=lambda s: s["hours"])
        return f"Even with new requests on hold, the team is {hrs(worst['hours'])} {worst['skill']} hours short in month {worst['month']}."
    if plan["money_short"]:
        return f"Even with new requests on hold, it is ${plan['money_short']:,.0f} over the budget."
    return ""
