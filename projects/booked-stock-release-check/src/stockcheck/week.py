"""Last week's made-up shop floor messages, and the ones that wait on Saturday night. Same seed, same week."""

import random
from decimal import Decimal

from .messages import FINISHED, PICKING

SEED = 20261228


def item(number, name, group, stock_unit, list_unit):
    return number, {"name": name, "group": group, "stock_unit": stock_unit, "list_unit": list_unit}


ITEMS = dict(
    [
        item("OIL-46", "bearing oil, grade 46", "oil", "L", "gal"),
        item("OIL-68", "gear oil, grade 68", "oil", "L", "gal"),
        item("GRS-EP2", "bearing grease", "grease", "kg", "lb"),
        item("PLT-SS", "stainless steel plate", "steel plate", "kg", "kg"),
        item("PLT-CS", "carbon steel plate", "steel plate", "kg", "kg"),
        item("CST-VOL", "volute casting", "casting", "ea", "ea"),
        item("SEAL-90", "shaft seal, 90 mm", "seal", "ea", "ea"),
        item("BRG-6320", "roller bearing", "bearing", "ea", "ea"),
        item("PNT-EPX", "epoxy paint", "paint", "L", "L"),
        item("BLT-M16", "flange bolt M16", "fastener", "ea", "ea"),
        item("PMP-H200", "horizontal pump H200", "pump", "ea", "ea"),
        item("PMP-V400", "vertical pump V400", "pump", "ea", "ea"),
    ]
)

DAYS = ("2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31", "2027-01-01")


def _number(rng, low, high, places):
    step = 10**places
    return Decimal(rng.randint(low * step, high * step)) / step


def _picking(rng, order, number, quantity, unit=None):
    line = {
        "ItemNumber": number,
        "ConsumptionBOMQuantity": Decimal(quantity),
        "ConsumptionDate": rng.choice(DAYS),
        "OperationNumber": rng.choice((10, 20, 30, 40)),
    }
    if unit:
        line["BOMUnitSymbol"] = unit
    return {"type": PICKING, "content": {"ProductionOrderNumber": order, "PickingListLines": [line]}}


def _finished(rng, order, number, good, bad=0, cause="None"):
    line = {"ItemNumber": number, "ReportedGoodQuantity": Decimal(good), "ReportAsFinishedDate": rng.choice(DAYS)}
    if bad:
        line["ReportedErrorQuantity"] = Decimal(bad)
        line["ErrorCause"] = cause
    return {"type": FINISHED, "content": {"ProductionOrderNumber": order, "ReportFinishedLines": [line]}}


def _numbered(prefix, messages):
    return [{"id": f"{prefix}{i:03d}", **m} for i, m in enumerate(messages, 1)]


def week():
    """320 messages."""
    rng = random.Random(SEED)

    def order():
        return f"PO-{rng.randint(4100, 4199)}"

    def picks(count, numbers, low, high, places=0, unit=None):
        made = []
        for _ in range(count):
            made.append(_picking(rng, order(), rng.choice(numbers), _number(rng, low, high, places), unit))
        return made

    body = []
    body += picks(37, ("OIL-46", "OIL-68"), 4, 60)
    body += picks(4, ("OIL-46", "OIL-68"), 4, 60, unit="gal")
    body += picks(20, ("GRS-EP2",), 1, 12, 1)
    body += picks(60, ("PLT-SS", "PLT-CS"), 40, 600, 1)
    body += picks(34, ("CST-VOL",), 1, 4)
    body += picks(29, ("SEAL-90",), 1, 6)
    body += picks(24, ("BRG-6320",), 1, 4)
    body += picks(24, ("PNT-EPX",), 1, 9, 4)
    body += picks(20, ("BLT-M16",), 8, 64)
    body.append(_picking(rng, order(), "BLT-M16", 0))
    for i in range(63):
        pump = rng.choice(("PMP-H200", "PMP-V400"))
        if i % 8 == 3:
            cause = ("Material", "Machine", "OperatingStaff", "Material")[(i // 8) % 4]
            body.append(_finished(rng, order(), pump, rng.randint(0, 2), 1, cause))
        else:
            body.append(_finished(rng, order(), pump, rng.randint(1, 3)))
    twice = next(m for m in body if m["content"].get("PickingListLines", [{}])[0].get("ItemNumber") == "SEAL-90")
    body.append(twice)
    rng.shuffle(body)
    # The one the page opens first, and a pump reported finished before its material is booked.
    body.insert(0, _picking(rng, "PO-4207", "OIL-46", 42))
    body.insert(1, _finished(rng, "PO-4208", "PMP-H200", 1))
    body.insert(210, _picking(rng, "PO-4208", "CST-VOL", 1))
    return _numbered("M", body)


def waiting():
    """14 messages written before Saturday night that the system has not yet booked."""
    rng = random.Random(SEED + 1)
    body = [_picking(rng, f"PO-{4300 + i}", "OIL-46" if i < 2 else "OIL-68", q) for i, q in enumerate((12, 30, 8))]
    body += [_picking(rng, f"PO-{4310 + i}", "GRS-EP2", q) for i, q in enumerate(("2.5", "4", "6.5"))]
    body += [_picking(rng, f"PO-{4320 + i}", "PLT-SS", q) for i, q in enumerate(("120", "85.5", "240", "61"))]
    body += [_finished(rng, f"PO-{4330 + i}", "PMP-V400", 1) for i in range(4)]
    return _numbered("W", body)
