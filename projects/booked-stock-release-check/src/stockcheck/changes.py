"""The made-up release: six changes, what each says it means to move, and the test its owner wrote."""

from decimal import Decimal

from .messages import FINISHED, PICKING


def _pick(item, qty, unit=None):
    line = {"ItemNumber": item, "ConsumptionBOMQuantity": Decimal(qty), "OperationNumber": 10}
    if unit:
        line["BOMUnitSymbol"] = unit
    return {"type": PICKING, "content": {"ProductionOrderNumber": "PO-TEST", "PickingListLines": [line]}}


def _finished(good, bad=0, cause="None"):
    line = {"ItemNumber": "PMP-H200", "ReportedGoodQuantity": Decimal(good)}
    if bad:
        line.update(ReportedErrorQuantity=Decimal(bad), ErrorCause=cause)
    return {"type": FINISHED, "content": {"ProductionOrderNumber": "PO-TEST", "ReportFinishedLines": [line]}}


def _expect(*rows):
    return {(item, place): Decimal(qty) for item, place, qty in rows}


RELEASE = [
    {
        "no": 1,
        "title": "Pumps rejected for a material fault go to rework hold",
        "plain": "Today they are booked as scrap.",
        "owner": "Marta",
        "team": "own production systems team",
        "rules": [("reason_place", "Material", "rework hold")],
        "statements": [
            {"group": "pump", "field": "place", "cause": "Material", "from": "scrap", "to": "rework hold"}
        ],
        "needs": [],
        "switch": False,
        "test": (_finished(1, 1, "Material"), _expect(("PMP-H200", "stock", 1), ("PMP-H200", "rework hold", 1))),
    },
    {
        "no": 2,
        "title": "Book 2 percent waste on steel plate",
        "plain": "Every kilogram used takes 1.02 kilograms out of stock.",
        "owner": "Jonas",
        "team": "outside partner",
        "rules": [("waste", "steel plate", "1.02")],
        "statements": [{"group": "steel plate", "field": "quantity", "factor": "1.02"}],
        "needs": [],
        "switch": True,
        "test": (_pick("PLT-SS", 100), _expect(("PLT-SS", "stock", -102))),
    },
    {
        "no": 3,
        "title": "Keep paint amounts to 3 decimals",
        "plain": "The journal shows litres of paint with three decimals.",
        "owner": "Lee",
        "team": "own data team",
        "rules": [("round", "paint", 3)],
        "statements": [],
        "needs": [],
        "switch": False,
        "test": (_pick("PNT-EPX", "1.2345"), _expect(("PNT-EPX", "stock", "-1.235"))),
    },
    {
        "no": 4,
        "title": "Make litres the unit in the parts list for oil and grease",
        "plain": "The parts list (what goes into a pump) counts liquids in litres, not gallons.",
        "owner": "Priya",
        "team": "finance and supply team",
        "rules": [("list_unit", "oil", "L"), ("list_unit", "grease", "L")],
        "statements": [],
        "needs": [],
        "switch": False,
        "test": (_pick("OIL-46", 10, "L"), _expect(("OIL-46", "stock", -10))),
    },
    {
        "no": 5,
        "title": "Book unused material sent back to the store",
        "plain": "A negative amount puts material back into stock.",
        "owner": "Tomas",
        "team": "own warehouse team",
        "rules": [("returns", 1)],
        "statements": [],
        "needs": [],
        "switch": True,
        "hand_test": {"by": "Tomas", "day": "Thursday"},
        "test": (_pick("SEAL-90", -2), _expect(("SEAL-90", "stock", 2))),
    },
    {
        "no": 6,
        "title": "Take test-run oil out of stock when a pump is finished",
        "plain": "Each good pump keeps 2.5 litres of oil from its test run.",
        "owner": "Noor",
        "team": "outside partner",
        "rules": [("per_pump", "OIL-46", "2.5")],
        "statements": [
            {"group": "oil", "field": "quantity per good pump", "item": "OIL-46", "unit": "L", "from": "0", "to": "2.5"}
        ],
        "needs": [4],
        "switch": True,
        "test": (_finished(2), _expect(("PMP-H200", "stock", 2), ("OIL-46", "stock", -5))),
    },
]
