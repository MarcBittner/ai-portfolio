"""The harness drawing: nodes, wires, and the edits that may be made to it.

A drawing is never changed in place. Each edit returns a new one that shares the untouched parts,
so every old revision stays readable for the three-way comparison after a merge.
"""
import math
import re

GAUGES = (22, 20, 18, 16, 14, 12, 10, 8)
FUSES = (3, 5, 7.5, 10, 15, 20, 25, 30, 40, 50, 60)
BUNDLES = ("mast", "deck")
WIRE_ID = re.compile(r"^w-[a-z0-9]{6,12}$")
MAX_WIRES = 24
WIRE_FIELDS = ("awg", "length", "fuse", "bundle")
UNITS = {"awg": "AWG", "length": "m", "fuse": "A fuse", "power": "W", "min_v": "V minimum", "bundle": "bundle"}


class Invalid(ValueError):
    pass


def number(value, low, high, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise Invalid(f"{name} must be a number")
    if not low <= value <= high:
        raise Invalid(f"{name} must be between {low} and {high}")
    return value


def one_of(value, allowed, name):
    if isinstance(value, bool) or not isinstance(value, (int, float, str, type(None))) or value not in allowed:
        raise Invalid(f"{name} must be one of {', '.join('none' if a is None else str(a) for a in allowed)}")
    return value


def check_wire_value(field, value):
    if field == "awg":
        return one_of(value, GAUGES, "Gauge")
    if field == "length":
        return number(value, 0.1, 30, "Length")
    if field == "fuse":
        return one_of(value, (None, *FUSES), "Fuse")
    if field == "bundle":
        return one_of(value, (None, *BUNDLES), "Bundle")
    raise Invalid("That wire value cannot be changed")


def check_node_value(node, field, value):
    if field == "pos":
        if not isinstance(value, list) or len(value) != 2:
            raise Invalid("Position must be two numbers")
        return [number(value[0], 0, 640, "x"), number(value[1], 0, 340, "y")]
    if node["kind"] != "load" or field not in ("power", "min_v"):
        raise Invalid("That value cannot be changed")
    return number(value, 1, 2000, "Power") if field == "power" else number(value, 5, 24, "Minimum voltage")


def find(doc, table, key):
    if not isinstance(key, str) or key not in doc[table]:
        raise Invalid("No such part on the drawing")
    return doc[table][key]


def apply(doc: dict, op: dict) -> dict:
    kind = op.get("kind")
    if kind == "set":
        table = {"wire": "wires", "node": "nodes"}.get(op.get("target") if isinstance(op.get("target"), str) else "")
        if not table:
            raise Invalid("Unknown target")
        item, field = find(doc, table, op.get("key")), op.get("field")
        value = (check_wire_value(field, op.get("value")) if table == "wires"
                 else check_node_value(item, field, op.get("value")))
        return {**doc, table: {**doc[table], item["id"]: {**item, field: value}}}
    if kind == "remove":
        item = find(doc, "wires", op.get("key"))
        return {**doc, "wires": {k: w for k, w in doc["wires"].items() if k != item["id"]}}
    if kind == "add":
        w = op.get("wire")
        if not isinstance(w, dict) or not isinstance(w.get("id"), str) or not WIRE_ID.match(w["id"]):
            raise Invalid("The new wire is incomplete")
        if w["id"] in doc["wires"]:
            raise Invalid("That wire is already on the drawing")
        if len(doc["wires"]) >= MAX_WIRES:
            raise Invalid(f"This demo stops at {MAX_WIRES} wires")
        a, b = find(doc, "nodes", w.get("a")), find(doc, "nodes", w.get("b"))
        if a is b:
            raise Invalid("A wire needs two different ends")
        wire = {"id": w["id"], "label": f"W{doc['next']}", "a": a["id"], "b": b["id"],
                **{f: check_wire_value(f, w.get(f)) for f in WIRE_FIELDS}}
        return {**doc, "wires": {**doc["wires"], wire["id"]: wire}, "next": doc["next"] + 1}
    if kind == "restore":
        return {**doc, "wires": {**doc["wires"], op["wire"]["id"]: op["wire"]}}
    raise Invalid("Unknown edit")


def show(field, value):
    if field == "awg":
        return f"{value} AWG"
    if value is None:
        return "no fuse" if field == "fuse" else "no bundle"
    return f"{value:g} {UNITS[field]}" if isinstance(value, (int, float)) else f"{value} {UNITS[field]}"


def describe(doc: dict, op: dict) -> str:
    """The edit in words. `doc` must hold the part the edit names."""
    if op["kind"] == "set":
        item = doc["wires" if op["target"] == "wire" else "nodes"][op["key"]]
        if op["field"] == "pos":
            return f"{item['label']} moved on the sheet"
        return f"{item['label']} to {show(op['field'], op['value'])}"
    if op["kind"] == "remove":
        return f"{doc['wires'][op['key']]['label']} deleted"
    w = op["wire"]
    ends = f"{doc['nodes'][w['a']]['label']} to {doc['nodes'][w['b']]['label']}"
    fuse = f", {show('fuse', w['fuse'])}" if w["fuse"] else ""
    return f"{'New wire' if op['kind'] == 'add' else 'Restored wire'} {ends}, {w['awg']} AWG, {w['length']:g} m{fuse}"


def sample() -> dict:
    nodes = [
        {"id": "BAT", "label": "BATTERY", "kind": "battery", "pos": [60, 180], "emf": 24.0, "ohms": 0.012},
        {"id": "PD1", "label": "FUSE PANEL", "kind": "panel", "pos": [205, 180]},
        {"id": "J1", "label": "MAST SPLICE", "kind": "splice", "pos": [435, 180]},
        {"id": "DRV", "label": "DRIVE", "kind": "load", "pos": [255, 50], "power": 380, "min_v": 21.0},
        {"id": "CPU", "label": "COMPUTER", "kind": "load", "pos": [310, 300], "power": 90, "min_v": 20.0},
        {"id": "HTR", "label": "HEATER", "kind": "load", "pos": [110, 300], "power": 120, "min_v": 18.0},
        {"id": "LID", "label": "LIDAR", "kind": "load", "pos": [560, 75], "power": 45, "min_v": 22.0},
        {"id": "RAD", "label": "RADIO", "kind": "load", "pos": [560, 290], "power": 35, "min_v": 21.0},
    ]
    wires = [
        ("BAT", "PD1", 8, 1.2, 50, None), ("PD1", "DRV", 12, 1.5, 25, "deck"), ("PD1", "J1", 14, 6.0, 10, "mast"),
        ("J1", "LID", 18, 1.5, None, "mast"), ("J1", "RAD", 18, 1.0, None, "mast"),
        ("PD1", "CPU", 16, 1.8, 7.5, "deck"), ("PD1", "HTR", 16, 2.0, 10, "deck"),
    ]
    return {
        "nodes": {n["id"]: n for n in nodes},
        "wires": {f"W{i}": {"id": f"W{i}", "label": f"W{i}", "a": a, "b": b, "awg": awg, "length": length,
                            "fuse": fuse, "bundle": bundle}
                  for i, (a, b, awg, length, fuse, bundle) in enumerate(wires, 1)},
        "next": len(wires) + 1,
    }
