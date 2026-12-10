"""Deterministic quote. Every line names its rule, its arithmetic and the home facts it used."""
from __future__ import annotations

import math

from .facts import CITIES, FIELDS, REQUIRED, valid

PRICE_BOOK = "sample price book v1"
INSULATION_FACTOR = {"poor": 1.3, "average": 1.0, "good": 0.8}


class MissingFacts(ValueError):
    def __init__(self, fields: list[str]):
        self.fields = fields
        super().__init__("confirm before pricing: " + ", ".join(FIELDS[f]["label"] for f in fields))


def clean(values: dict) -> dict:
    out = {}
    for key, spec in FIELDS.items():
        v = values.get(key)
        if v in (None, ""):
            v = spec["default"]
        elif "range" in spec or isinstance(spec["options"][0], int):
            try:
                v = int(str(v))
            except ValueError:
                v = None
        out[key] = v if v is not None and valid(key, v) else None
    missing = [k for k in FIELDS if out[k] is None and (k in REQUIRED or values.get(k) not in (None, ""))]
    if missing:
        raise MissingFacts(missing)
    return out


def _line(id_: str, label: str, amount: int, rule: str, math_: str, uses: list[str]) -> dict:
    return {"id": id_, "label": label, "amount": amount, "rule": rule, "math": math_, "uses": uses}


def quote(values: dict) -> dict:
    f = clean(values)
    per_sqft, factor = CITIES[f["city"]], INSULATION_FACTOR[f["insulation"]]
    load = round(f["sqft"] * per_sqft * factor)
    tons = min(5.0, max(1.5, math.ceil(load / 12000 * 2) / 2))
    ducted = f["ducts"] != "none"
    lines = []
    if load > 60000:
        raise ValueError(f"design load {load:,} BTU/h is above one 5 ton system; this home needs an in-person design")
    if ducted:
        amount = round(4200 + 900 * tons)
        lines.append(_line("equipment", f"{tons:g} ton ducted heat pump", amount, "ducts exist, so reuse them: $4,200 + $900 per ton", f"$4,200 + $900 x {tons:g}", ["ducts", "sqft", "city", "insulation"]))
        days = 2
    else:
        heads = max(1, math.ceil(f["sqft"] / 500))
        amount = 3000 + 1350 * heads
        lines.append(_line("equipment", f"{tons:g} ton ductless system, {heads} indoor units", amount, "no ducts: $3,000 outdoor unit + $1,350 per indoor unit, one per 500 sq ft", f"$3,000 + $1,350 x {heads}", ["ducts", "sqft"]))
        days = 3 if heads > 3 else 2
    lines.append(_line("labor", f"Installation, {days} crew days", 1600 * days, "$1,600 per crew day", f"$1,600 x {days}", ["ducts", "sqft"]))
    if f["ducts"] == "leaky":
        lines.append(_line("ducts", "Duct sealing and repair", 1450, "leaky ducts are sealed before a heat pump goes on them", "flat $1,450", ["ducts"]))
        if f["year_built"] < 1980:
            lines.append(_line("asbestos", "Asbestos test before duct work", 350, "homes built before 1980 are tested before ducts are opened", "flat $350", ["year_built", "ducts"]))
    upgrade = f["panel_amps"] < 100 or (f["panel_amps"] == 100 and tons >= 3) or (f["panel_amps"] == 125 and tons >= 4)
    if upgrade:
        lines.append(_line("panel", "Electrical panel upgrade to 200 A", 4200, f"a {f['panel_amps']} A panel cannot carry a {tons:g} ton system", "flat $4,200", ["panel_amps", "sqft", "insulation"]))
    lines.append(_line("permit", "Permit and inspection", 480, "every install is permitted", "flat $480", []))
    if f["heat_now"] == "gas":
        lines.append(_line("rebate_gas", "Gas-to-heat-pump rebate (sample program)", -1000, "replacing gas heat qualifies", "flat -$1,000", ["heat_now"]))
    if upgrade:
        lines.append(_line("rebate_panel", "Panel upgrade rebate (sample program)", -500, "panel upgrade done for electrification qualifies", "flat -$500", ["panel_amps"]))
    return {
        "facts": f,
        "load_btu": load,
        "load_math": f"{f['sqft']:,} sq ft x {per_sqft} BTU/h ({f['city']}) x {factor} ({f['insulation']} insulation) = {load:,} BTU/h, so {tons:g} tons",
        "tons": tons,
        "system": "ducted" if ducted else "ductless",
        "panel_upgrade": upgrade,
        "install_days": days,
        "lines": lines,
        "total": sum(line["amount"] for line in lines),
        "price_book": PRICE_BOOK,
    }
