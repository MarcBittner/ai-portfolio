"""What the rental house owns: items, what must travel with them, depots and lanes."""
import re
from dataclasses import dataclass, field
from datetime import date

TODAY = date(2026, 3, 2)
TURNAROUND_DAYS = 2
TRUCK_CASES = 48
PARTNER_LEAD_DAYS = 2
TRUCK_LEAD_DAYS = 1


@dataclass(frozen=True)
class Item:
    code: str
    name: str
    rate: int          # what the customer pays, per unit and week
    partner_rate: int  # what a partner house charges us, per unit and week
    partner_qty: int
    per_case: int
    pattern: str
    needs: dict[str, tuple[int, int]] = field(default_factory=dict)  # accessory -> (how many, for each N units)
    rigging: bool = False
    accessory: bool = False


HEAD = {"CLMP": (2, 1), "SFTY": (1, 1), "MULT": (1, 6)}
ITEMS = {i.code: i for i in [
    Item("PRF7", "Orrin 700 Profile", 210, 260, 20, 2,
         r"orrins?(?: 700s?)?(?: profiles?)?|700s? profiles?|700s|profiles?", HEAD),
    Item("WSH4", "Halden 400 LED Wash", 95, 120, 30, 4,
         r"haldens? 400s?(?: led)?(?: wash(?:es)?)?|400s? (?:led )?wash(?:es)?|400s", HEAD),
    Item("WSH9", "Halden 900 LED Wash", 160, 200, 12, 2,
         r"haldens? 900s?(?: led)?(?: wash(?:es)?)?|900s? (?:led )?wash(?:es)?|900s", HEAD),
    Item("BEM3", "Kestrel 300 Beam", 120, 150, 24, 2,
         r"kestrels?(?: 300s?)?(?: beams?)?|300s? beams?|300s|beams?", HEAD),
    Item("STRB", "Flint LED Strobe", 70, 90, 20, 4, r"(?:flint )?(?:led )?strobes?|flints?",
         {"CLMP": (1, 1), "SFTY": (1, 1), "MULT": (1, 12)}),
    Item("HAZE", "Drift Hazer", 90, 110, 6, 1, r"(?:drift )?hazers?|haze machines?", {"FLUD": (2, 1)}),
    Item("DESK", "Marlow Lighting Console", 900, 1100, 1, 1,
         r"(?:marlow )?(?:lighting )?(?:consoles?|desks?)|marlows?"),
    Item("MOTR", "1 Ton Chain Motor", 60, 80, 20, 1,
         r"(?:1|one)[ -]ton (?:chain )?(?:motors?|hoists?)|(?:chain )?(?:motors?|hoists?)", rigging=True),
    Item("TRUS", "Box Truss 10 ft", 35, 50, 40, 4,
         r"(?:(?:sticks?|sections?|pieces?) of )?(?:10[ -]?(?:ft|foot) )?(?:box )?truss(?: 10 ?ft)?", rigging=True),
    Item("CLMP", "Half Coupler Clamp", 0, 1, 500, 60, r"(?:half coupler )?clamps?|half couplers?", accessory=True),
    Item("SFTY", "Safety Cable", 0, 1, 500, 200, r"safety cables?|safeties", accessory=True),
    Item("MULT", "Multicable 100 ft", 0, 18, 60, 6, r"multicables?(?: 100 ?ft)?", accessory=True),
    Item("FLUD", "Haze Fluid 4 L", 0, 25, 40, 4, r"(?:haze )?fluids?", accessory=True),
]}

# Words that name a family, not one item.
FAMILIES = [
    (r"haldens?(?: led)?(?: wash(?:es)?)?|(?:led )?wash(?:es)?", ["WSH4", "WSH9"]),
    (r"moving (?:heads?|lights?)|movers?", ["PRF7", "BEM3"]),
]

DEPOTS = {"COL": "Columbus", "ATL": "Atlanta", "DEN": "Denver"}
_LANES = {("ATL", "COL"): (1, 1400), ("COL", "DEN"): (2, 2600), ("ATL", "DEN"): (2, 2900)}


def lane(a: str, b: str) -> tuple[int, int]:
    """Days on the road and the price of one truck, there and back."""
    return _LANES[tuple(sorted((a, b)))]


_PATTERNS = [(re.compile(rf"\b(?:{i.pattern})\b", re.I), [i.code]) for i in ITEMS.values()]
_PATTERNS += [(re.compile(rf"\b(?:{p})\b", re.I), codes) for p, codes in FAMILIES]


def mentions(text: str) -> list[tuple[int, int, list[str]]]:
    """Items named in the text as (start, end, possible codes). The longest name wins."""
    found = [(m.start(), m.end(), codes) for rx, codes in _PATTERNS for m in rx.finditer(text)]
    found.sort(key=lambda f: (f[0] - f[1], len(f[2])))
    out: list[tuple[int, int, list[str]]] = []
    for f in found:
        if all(f[1] <= o[0] or f[0] >= o[1] for o in out):
            out.append(f)
    return sorted(out, key=lambda f: f[0])


def units(qty: int, code: str) -> str:
    name = ITEMS[code].name
    if qty != 1 and name[-3:].strip().lower() not in ("ft", "l"):
        name += "es" if name.endswith("sh") else "s"
    return f"{qty} {name}"


def accessories(lines: dict[str, int]) -> dict[str, int]:
    out: dict[str, int] = {}
    for code, qty in lines.items():
        for acc, (n, per) in ITEMS[code].needs.items():
            out[acc] = out.get(acc, 0) + -(-qty // per) * n
    return out
