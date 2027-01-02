"""Books the same messages as today and with the release, and says which differences somebody asked for.

Nothing here reads a change's title or label: it only books with and without it.
"""

from decimal import Decimal
from itertools import combinations

from .messages import FINISHED
from .system import book, configure, convert

# Stock differences of this size or less, per message and item, are rounding.
LIMIT = Decimal("0.005")


def totals(booked):
    out = {}
    for entry in booked.entries:
        key = (entry.item, entry.place)
        out[key] = out.get(key, 0) + entry.qty
    return out


def same_stock(a, b):
    if a is None or b is None:
        return a is b
    return all(abs(a.get(k, 0) - b.get(k, 0)) <= LIMIT for k in a.keys() | b.keys())


def stock(booked):
    return None if booked.refused else totals(booked)


def expected(today, message, statements, items):
    """Today's stock movement as the statements say it will be after the release."""
    if today.refused:
        return None
    out = totals(today)
    finished = message["type"] == FINISHED
    for s in statements:
        if s["field"] == "quantity":
            for (number, place), qty in list(out.items()):
                if items[number]["group"] == s["group"] and qty < 0:
                    out[number, place] = qty * Decimal(s["factor"])
        elif s["field"] == "place" and finished:
            if any(line.get("ErrorCause") == s["cause"] for line in message["content"]["ReportFinishedLines"]):
                for (number, place), qty in list(out.items()):
                    if items[number]["group"] == s["group"] and place == s["from"]:
                        del out[number, place]
                        out[number, s["to"]] = out.get((number, s["to"]), 0) + qty
        elif s["field"] == "quantity per good pump" and finished:
            good = sum(line.get("ReportedGoodQuantity", 0) for line in message["content"]["ReportFinishedLines"])
            key = (s["item"], "stock")
            more = (Decimal(s["to"]) - Decimal(s["from"])) * good
            out[key] = out.get(key, 0) - convert(more, s["unit"], items[s["item"]]["stock_unit"])
    return out


def _with_needs(change, changes):
    chosen = {change["no"]: change}
    for other in changes:
        if other["no"] in change["needs"]:
            chosen.update({c["no"]: c for c in _with_needs(other, changes)})
    return list(chosen.values())


def own_test(change, release, items):
    message, wanted = change["test"]
    booked = book(configure(_with_needs(change, release), items), message)
    return same_stock(stock(booked), wanted)


def analyse(changes, items, messages):
    configs = {}

    def booked(numbers, i):
        key = frozenset(numbers)
        if key not in configs:
            configs[key] = (configure([c for c in changes if c["no"] in key], items), {})
        config, done = configs[key]
        if i not in done:
            done[i] = book(config, messages[i])
        return done[i]

    statements = {c["no"]: c["statements"] for c in changes}
    everything = frozenset(statements)
    today = [booked((), i) for i in range(len(messages))]
    after = [booked(everything, i) for i in range(len(messages))]

    def explained(numbers, i):
        said = [s for no in sorted(numbers) for s in statements[no]]
        return same_stock(stock(booked(numbers, i)), expected(today[i], messages[i], said, items))

    unexplained = [i for i in range(len(messages)) if not explained(everything, i)]

    causes, together = {}, set()
    for i in unexplained:
        singles = [no for no in sorted(everything) if explained(everything - {no}, i)]
        if len(singles) > 1:
            alone = [c for c in changes if c["no"] in singles]
            wrong = [c["no"] for c in alone if not explained({x["no"] for x in _with_needs(c, changes)}, i)]
            if wrong:
                singles = wrong
            else:
                together.add(tuple(singles))
        if not singles:
            pairs = [p for p in combinations(sorted(everything), 2) if explained(everything - set(p), i)]
            singles = sorted({no for p in pairs for no in p}) or sorted(everything)
        causes[i] = singles

    status, wanted, wrong, touched = {}, {}, {}, {}
    for change in changes:
        no = change["no"]
        # A change that needs this one is left off both sides, or its bookings would count as this one's.
        base = everything - {c["no"] for c in changes if c is not change and change in _with_needs(c, changes)}
        having = [booked(base, i) for i in range(len(messages))]
        without = [booked(base - {no}, i) for i in range(len(messages))]
        touched[no] = sum(a != b for a, b in zip(having, without, strict=True))
        wanted[no] = sum(
            i not in causes and not same_stock(stock(a), stock(b))
            for i, (a, b) in enumerate(zip(having, without, strict=True))
        )
        wrong[no] = sum(no in found for found in causes.values())
        if wrong[no]:
            status[no] = "held"
        elif touched[no]:
            status[no] = "go"
        else:
            status[no] = "hand" if change.get("hand_test") else "needs-hand"

    return {
        "status": status,
        "wanted": wanted,
        "wrong": wrong,
        "touched": touched,
        "unexplained": unexplained,
        "causes": causes,
        "together": sorted(together),
        "refused": sum(bool(a.refused) and not t.refused for a, t in zip(after, today, strict=True)),
        "differs": sum(not same_stock(stock(a), stock(t)) for a, t in zip(after, today, strict=True)),
        "today": today,
        "after": after,
    }
