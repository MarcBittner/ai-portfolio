"""Writes 60 made-up releases from a seed, and in a second file which of them carry a planted fault.

The check reads releases.json only.
"""

import json
import random
from decimal import Decimal
from pathlib import Path

from .check import expected
from .messages import FINISHED, PICKING
from .system import book, configure

# item number per role; the roles are the same in both sets, the items and amounts are not
FIRST_ITEMS = {
    "oil": ("OIL-46", "L", "gal"),
    "grease": ("GRS-EP2", "kg", "lb"),
    "steel": ("PLT-SS", "kg", "kg"),
    "casting": ("CST-VOL", "ea", "ea"),
    "seal": ("SEAL-90", "ea", "ea"),
    "paint": ("PNT-EPX", "L", "L"),
    "coolant": ("CLT-20", "L", "L"),
    "pump": ("PMP-H200", "ea", "ea"),
    "scale": 1,
}
SECOND_ITEMS = {
    "oil": ("LUB-VG100", "L", "gal"),
    "grease": ("GRS-MOLY", "kg", "lb"),
    "steel": ("BAR-4140", "kg", "kg"),
    "casting": ("CST-IMP", "ea", "ea"),
    "seal": ("ORING-210", "ea", "ea"),
    "paint": ("PNT-ZNC", "L", "L"),
    "coolant": ("CLT-55", "L", "L"),
    "pump": ("PMP-S90", "ea", "ea"),
    "scale": 3,
}
GROUPS = ("oil", "grease", "steel", "casting", "seal", "paint", "coolant", "pump")
FAULTS = ("unit", "decimals", "reason code", "must field", "together", "more than stated")
UNSEEN = ("unseen return", "unseen rounding", "unseen reason code", "unseen unit")


def items_of(roles):
    return {
        roles[g][0]: {"name": g, "group": g, "stock_unit": roles[g][1], "list_unit": roles[g][2]} for g in GROUPS
    }


def _pick(number, qty, unit=None, operation=10):
    line = {"ItemNumber": number, "ConsumptionBOMQuantity": Decimal(qty), "ConsumptionDate": "2026-12-29"}
    if operation:
        line["OperationNumber"] = operation
    if unit:
        line["BOMUnitSymbol"] = unit
    return {"type": PICKING, "content": {"ProductionOrderNumber": "PO-5000", "PickingListLines": [line]}}


def _finished(number, good, bad=0, cause="None"):
    line = {"ItemNumber": number, "ReportedGoodQuantity": Decimal(good)}
    if bad:
        line.update(ReportedErrorQuantity=Decimal(bad), ErrorCause=cause)
    return {"type": FINISHED, "content": {"ProductionOrderNumber": "PO-5000", "ReportFinishedLines": [line]}}


def _week(rng, roles):
    """320 messages: no return, no coolant, no reject by operating staff. Only seal lines name their unit."""
    scale = roles["scale"]

    def amount(low, high, places=0):
        step = 10**places
        return Decimal(rng.randint(low * scale * step, high * scale * step)) / step

    out = []
    plan = (("oil", 46, 4, 60, 0), ("grease", 30, 1, 12, 1), ("steel", 76, 40, 600, 1), ("casting", 38, 1, 4, 0),
            ("seal", 38, 1, 6, 0), ("paint", 30, 1, 9, 4))
    for group, count, low, high, places in plan:
        for _ in range(count):
            operation = None if rng.random() < 0.1 else rng.choice((10, 20, 30))
            unit = "ea" if group == "seal" else None
            out.append(_pick(roles[group][0], amount(low, high, places), unit, operation))
    causes = ("Material", "Machine")
    for i in range(62):
        if i % 5 == 0:
            out.append(_finished(roles["pump"][0], rng.randint(0, 2), 1, causes[(i // 5) % 2]))
        else:
            out.append(_finished(roles["pump"][0], rng.randint(1, 3)))
    rng.shuffle(out)
    return [{"id": f"G{i:03d}", **m} for i, m in enumerate(out, 1)]


class _Change:
    """One kind of change: its rules, what it says it moves, and the group it works on."""

    def __init__(self, group, rules, statements=()):
        self.group, self.rules, self.statements = group, [list(r) for r in rules], list(statements)


def _waste(rng, group, real=None, also=None):
    stated = rng.choice(("1.01", "1.02", "1.03", "1.05"))
    rules = [("waste", group, real or stated)]
    if also:
        rules.append(("waste", also, stated))
    return _Change(group, rules, [{"group": group, "field": "quantity", "factor": stated}])


def _wanted(rng, roles, taken):
    options = []
    for group in ("steel", "casting", "paint"):
        if group not in taken:
            options.append(_waste(rng, group))
    if "pump" not in taken:
        cause = rng.choice(("Material", "Machine"))
        statement = {"group": "pump", "field": "place", "cause": cause, "from": "scrap", "to": "rework hold"}
        options.append(_Change("pump", [("reason_place", cause, "rework hold")], [statement]))
    if "oil" not in taken:
        number, _, unit = roles["oil"]
        litres = rng.choice(("0.5", "1", "2"))
        statement = {"group": "oil", "field": "quantity per good pump", "item": number, "unit": unit,
                     "from": "0", "to": litres}
        options.append(_Change("oil", [("per_pump", number, litres)], [statement]))
    return rng.choice(options) if options else None


def _harmless(rng, taken):
    options = []
    if "paint" not in taken:
        options.append(_Change("paint", [("round", "paint", 3)]))
    if "seal" not in taken:
        options.append(_Change("seal", [("list_unit", "seal", "box")]))
    if "date" not in taken:
        options.append(_Change("date", [("require", "ConsumptionDate")]))
    if "returns" not in taken and rng.random() < 0.3:
        options.append(_Change("returns", [("returns", 1)]))
    return rng.choice(options) if options else None


def _fault(rng, kind):
    """The faulty change or changes, and the groups no other change in the release may work on."""
    if kind == "unit":
        group, unit = rng.choice((("oil", "L"), ("grease", "kg")))
        return [_Change(group, [("list_unit", group, unit)])], {group}
    if kind == "decimals":
        group = rng.choice(("grease", "paint"))
        return [_Change(group, [("round", group, 0)])], {group}
    if kind == "reason code":
        table = {"None": "scrap", "Material": "scrap", "Machine": "scrap", "OperatingStaff": "scrap"}
        del table[rng.choice(("Material", "Machine"))]
        return [_Change("pump", [("reason_table", table)])], {"pump"}
    if kind == "must field":
        return [_Change("operation", [("require", "OperationNumber")])], {"operation"}
    if kind == "together":
        return [_Change("seal", [("round", "seal", 0)]), _Change("seal", [("list_unit", "seal", "box")])], {"seal"}
    if kind == "more than stated":
        group, other = rng.choice((("steel", "casting"), ("casting", "paint"), ("paint", "steel")))
        return [_waste(rng, group, also=other)], {group, other}
    if kind == "unseen return":
        return [_Change("returns", [("returns", -1)])], {"returns"}
    if kind == "unseen rounding":
        return [_Change("coolant", [("round", "coolant", 0)])], {"coolant"}
    if kind == "unseen reason code":
        table = {"None": "scrap", "Material": "scrap", "Machine": "scrap"}
        return [_Change("pump", [("reason_table", table)])], {"pump"}
    return [_Change("coolant", [("list_unit", "coolant", "gal")])], {"coolant"}


def _own_test(change, roles, items):
    """The tidy message an author tries a change with, and the booking they mean it to give."""
    group = change.group
    if group == "pump":
        statement = next(iter(change.statements), None)
        cause = statement["cause"] if statement else "None"
        bad = 1 if statement else 0
        message = _finished(roles["pump"][0], 1, bad, cause)
    elif group == "oil" and change.statements:
        message = _finished(roles["pump"][0], 2)
    else:
        real = group if group in GROUPS else "steel"
        message = _pick(roles[real][0], 20, roles[real][2])
    meant = expected(book(configure([], items), message), message, change.statements, items)
    return message, [[item, place, str(qty)] for (item, place), qty in meant.items()]


def _release(rng, roles, items, kind):
    changes, taken = _fault(rng, kind) if kind else ([], set())
    faulty = list(changes)
    wanted_some = not kind and rng.random() < 0.85
    size = rng.randint(max(3, len(changes) + 1), 5)
    for attempt in range(30):
        if len(changes) >= size:
            break
        use_wanted = (wanted_some and attempt == 0) or rng.random() < 0.5
        extra = _wanted(rng, roles, taken) if use_wanted else _harmless(rng, taken)
        if extra:
            changes.append(extra)
            taken.add(extra.group)
    rng.shuffle(changes)
    written = []
    for no, change in enumerate(changes, 1):
        message, meant = _own_test(change, roles, items)
        written.append({"no": no, "rules": change.rules, "statements": change.statements, "needs": [],
                        "test": {"message": message, "expect": meant}})
    planted = [no for no, change in enumerate(changes, 1) if change in faulty]
    return written, planted


def write(folder, seed, roles):
    rng = random.Random(seed)
    items = items_of(roles)
    kinds = [FAULTS[i % len(FAULTS)] for i in range(26)] + list(UNSEEN) + [None] * 30
    rng.shuffle(kinds)
    releases, truth = [], []
    for n, kind in enumerate(kinds, 1):
        changes, planted = _release(rng, roles, items, kind)
        releases.append({"id": n, "changes": changes, "messages": _week(rng, roles)})
        truth.append({"id": n, "faulty": bool(kind), "kind": kind or "none", "changes": planted})
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "releases.json").write_text(json.dumps({"items": items, "releases": releases}, default=str))
    (folder / "truth.json").write_text(json.dumps(truth))
