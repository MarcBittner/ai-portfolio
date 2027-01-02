"""The stand-in that books shop floor messages: today's rules, and the rules a change brings.

These rules are the stand-in's own. In particular: a line sent without a unit is read in the parts list's unit,
and a reject cause that no table maps is booked as good stock.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple

from .messages import ERROR_CAUSES, FINISHED

# unit: (dimension, size in the dimension's base unit)
UNITS = {
    "L": ("volume", Decimal(1)),
    "gal": ("volume", Decimal("3.785411784")),
    "kg": ("weight", Decimal(1)),
    "lb": ("weight", Decimal("0.45359237")),
    "ea": ("count", Decimal(1)),
    "box": ("count", Decimal(10)),
}
SIX_PLACES = Decimal("0.000001")


class Entry(NamedTuple):
    item: str
    place: str
    qty: Decimal  # stock unit; negative takes out of stock
    list_qty: Decimal  # the journal line, in the parts list's unit
    list_unit: str


class Booked(NamedTuple):
    entries: tuple
    refused: str = ""


def convert(qty, unit, into):
    return qty * UNITS[unit][1] / UNITS[into][1]


def _six(value):
    return value.quantize(SIX_PLACES, rounding=ROUND_HALF_UP)


def configure(changes, items):
    """Today's rules with the given changes applied."""
    config = {
        "items": {number: dict(item) for number, item in items.items()},
        "places": {cause: "scrap" for cause in ERROR_CAUSES},
        "waste": {},
        "round": {},
        "required": [],
        "returns": 0,
        "per_pump": [],
    }
    for change in sorted(changes, key=lambda c: c["no"]):
        for kind, *args in change["rules"]:
            if kind == "list_unit":
                group, unit = args
                for item in config["items"].values():
                    if item["group"] == group and UNITS[item["list_unit"]][0] == UNITS[unit][0]:
                        item["list_unit"] = unit
            elif kind == "waste":
                config["waste"][args[0]] = Decimal(args[1])
            elif kind == "reason_place":
                config["places"][args[0]] = args[1]
            elif kind == "reason_table":
                config["places"] = dict(args[0])
            elif kind == "round":
                config["round"][args[0]] = int(args[1])
            elif kind == "require":
                config["required"].append(args[0])
            elif kind == "returns":
                config["returns"] = int(args[0])
            elif kind == "per_pump":
                config["per_pump"].append((args[0], Decimal(args[1])))
            else:
                raise ValueError(f"unknown rule {kind}")
    return config


def _pick(config, line):
    for field in config["required"]:
        if field not in line:
            return Booked((), f"{field} is required")
    item = config["items"][line["ItemNumber"]]
    unit = line.get("BOMUnitSymbol") or item["list_unit"]
    if UNITS.get(unit, ("?",))[0] != UNITS[item["stock_unit"]][0]:
        return Booked((), f"unit {unit} does not fit this item")
    qty = line.get("ConsumptionBOMQuantity", Decimal(0))
    if qty < 0:
        if not config["returns"]:
            return Booked((), "this journal takes no returns")
        qty *= config["returns"]  # -1 is a change that books a return the wrong way round
    qty *= config["waste"].get(item["group"], 1)
    stock = convert(qty, unit, item["stock_unit"])
    listed = convert(stock, item["stock_unit"], item["list_unit"])
    if item["group"] in config["round"]:
        step = Decimal(1).scaleb(-config["round"][item["group"]])
        listed = listed.quantize(step, rounding=ROUND_HALF_UP)
        stock = convert(listed, item["list_unit"], item["stock_unit"])
    return Booked((Entry(line["ItemNumber"], "stock", _six(-stock), _six(listed), item["list_unit"]),))


def _finish(config, line):
    pump = line["ItemNumber"]
    good = line.get("ReportedGoodQuantity", Decimal(0))
    bad = line.get("ReportedErrorQuantity", Decimal(0))
    entries = []
    if good:
        entries.append(Entry(pump, "stock", _six(good), _six(good), "ea"))
    if bad:
        place = config["places"].get(line.get("ErrorCause", "None"), "stock")
        entries.append(Entry(pump, place, _six(bad), _six(bad), "ea"))
    for number, per_pump in config["per_pump"]:
        if good:
            item = config["items"][number]
            listed = per_pump * good
            stock = convert(listed, item["list_unit"], item["stock_unit"])
            entries.append(Entry(number, "stock", _six(-stock), _six(listed), item["list_unit"]))
    return Booked(tuple(entries))


def book(config, message):
    if message["type"] == FINISHED:
        book_line, lines = _finish, message["content"]["ReportFinishedLines"]
    else:
        book_line, lines = _pick, message["content"]["PickingListLines"]
    entries = []
    for line in lines:
        booked = book_line(config, line)
        if booked.refused:
            return booked
        entries += booked.entries
    return Booked(tuple(entries))


def book_all(config, messages):
    return [book(config, m) for m in messages]
