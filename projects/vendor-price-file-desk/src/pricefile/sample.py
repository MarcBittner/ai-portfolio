"""Invented vendors, catalogues and price files. A fixed seed gives every visitor the same ones."""

import csv
import io
import random
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

from .engine import Product, Terms, cents, price_steps
from .grid import Grid

D = Decimal


@dataclass(frozen=True)
class SampleVendor:
    key: str
    name: str
    terms: Terms
    saved_cost: str
    saved_basis: dict[str, str]
    products: list[Product]


@dataclass(frozen=True)
class SampleFile:
    id: str
    vendor: str
    label: str
    file_name: str
    grid: Grid
    email: str = ""
    ended: list[str] = field(default_factory=list)


# size, area in square feet, freight to us, how many in a carton
SIZES = [("2' x 3'", 6, "6.50", 6), ("2'6\" x 8'", 20, "11.00", 2), ("5' x 8'", 40, "18.00", 1),
         ("8' x 10'", 80, "34.00", 1), ("9' x 12'", 108, "46.00", 1)]
RUGS = {
    # collection: cost per square foot, rise in October, SKU style, colours
    "Marlow": ("2.10", "1.00", "MAR", ["Slate", "Ivory", "Rust", "Moss"]),
    "Tessel": ("3.40", "1.00", "TES", ["Navy", "Sand", "Clay"]),
    "Oriel": ("2.80", "1.00", "ORI", ["Dove", "Ink", "Wheat"]),
    "Kelda": ("4.10", "1.04", "KEL", ["Bone", "Charcoal", "Sage", "Plum"]),
    "Braemar": ("3.90", "1.04", "004", ["Heather", "Peat", "Loch"]),
    "Sorrel": ("2.45", "1.04", "007", ["Copper", "Fern", "Cream"]),
    "Halden": ("5.20", "1.04", "HAL", ["Natural", "Graphite", "Indigo"]),
    "Wexcombe": ("1.95", "1.00", "WEX", ["Stone", "Teal", "Ochre", "Rose"]),
    "Pellam": ("2.70", "1.04", "PEL", ["Ash", "Olive", "Brick"]),
    "Corvane": ("6.10", "1.06", "COR", ["Pearl", "Onyx", "Tobacco"]),
    "Lindow": ("1.60", "1.00", "0E", ["Grey", "Blush", "Mist"]),
    "Ansty": ("3.15", "1.04", "ANS", ["Flax", "Denim", "Saffron", "Snow"]),
}
EMAIL = """Hi all,

The October price list is attached. Hand-tufted lines go up 4%, Corvane goes up 6%, the rest holds.
Runners now ship two to a carton and the list shows the carton price.
The Marlow and Tessel collections are discontinued, so please close them out.
Oriel is back-ordered until December, not discontinued.

Vendor desk, Fennwick Rug Mill"""
RUG_HEADER = ["Item #", "Description", "Collection", "Size", "Carton Qty", "Stocking Dealer", "Drop Ship", "MAP",
              "MSRP", "UPC"]


def _sku(style: str, colour: int, size: int, n: int) -> str:
    if style.startswith("00"):
        return f"{style}{21 + colour * 13:02d}{size + 1}{n % 10}"
    if style == "0E":
        return f"{n % 80 + 11}E{colour + 3:02d}"
    return f"{style}-{colour + 1}{size + 1}0{n % 10}"


@lru_cache(maxsize=1)
def _rugs() -> tuple[SampleVendor, dict[str, tuple[Decimal, int, str, str, str]]]:
    """The September catalogue, and what the mill really charges in October by SKU."""
    rng = random.Random(258)
    terms = Terms(D("2.10"), {"Kelda": 20})
    products, october = [], {}
    n = 0
    for name, (foot, rise, style, colours) in RUGS.items():
        for c, colour in enumerate(colours):
            for s, (size, area, freight, carton) in enumerate(SIZES):
                n += 1
                cost = (D(foot) * area * D(str(round(rng.uniform(0.94, 1.08), 2)))).quantize(D("0.1"), ROUND_HALF_UP)
                cost = cents(cost - D("0.05"))
                sku = _sku(style, c, s, n)
                new = cents(cost * D(rise))
                floor = None
                if name in ("Halden", "Corvane", "Braemar"):
                    floor = cents((cost * D("2.35")).quantize(D(1)) + D("9.00"))
                units = max(0, int(rng.gauss(9 if area > 30 else 6, 4)))
                price = price_steps(cost, 1, D(freight), floor, name, terms).price
                products.append(Product(sku, f"{name} {colour} rug {size}", name, cost, D(freight), floor, price,
                                        units))
                october[sku] = (new, carton, size, name, colour)
    # Two SKUs that a spreadsheet turns into the same number, 9.70E+06.
    for sku, colour in (("97E05", "Storm"), ("970E4", "Pebble")):
        p = Product(sku, f"Lindow {colour} rug 5' x 8'", "Lindow", D("63.95"), D("18.00"), None,
                    price_steps(D("63.95"), 1, D("18.00"), None, "Lindow", terms).price, 5)
        products.append(p)
        october[sku] = (p.cost, 1, "5' x 8'", "Lindow", colour)
    vendor = SampleVendor("fennwick", "Fennwick Rug Mill", terms, "Dealer Cost", {"2": "each", "6": "each"}, products)
    return vendor, october


def _through_a_spreadsheet(sku: str) -> str:
    """What is left of a SKU after someone opens the list in a spreadsheet and saves it."""
    if sku.isdigit():
        return str(int(sku))
    left, e, right = sku.partition("E")
    if e and left.isdigit() and right.isdigit():
        return f"{D(sku):.2E}".replace("E+", "E+0")
    return sku


def _rug_line(p: Product, cost: Decimal, carton: int, size: str, line: int, floor: Decimal | None) -> list[str]:
    listed = cost * (carton if carton == 2 else 1)
    stocking = cents(listed * D("0.88"))
    retail = cents(cost * 3)
    return [_through_a_spreadsheet(p.sku), p.name, p.collection, size, str(carton), f"{stocking:,.2f}",
            f"{listed:,.2f}", f"{floor:,.2f}" if floor else "", f"{retail:,.2f}", f"8400127{line:05d}"]


def _rug_october() -> Grid:
    vendor, october = _rugs()
    out = [["FENNWICK RUG MILL"], ["Price list, effective October 1"], RUG_HEADER]
    # Dropped without a word: five SKUs from collections that go on.
    silent = {p.sku for p in vendor.products if p.collection in ("Ansty", "Pellam")}
    silent = set(sorted(silent)[::7][:5])
    kept_marlow = {p.sku for p in vendor.products if p.collection == "Marlow"}
    kept_marlow = set(sorted(kept_marlow)[2:20:9])
    for p in vendor.products:
        cost, carton, size, name, colour = october[p.sku]
        if name in ("Tessel", "Oriel") or p.sku in silent or (name == "Marlow" and p.sku not in kept_marlow):
            continue
        floor = cents(p.map * D("1.04")) if p.map else None
        row = _rug_line(p, cost, carton, size, len(out), floor)
        if (name, colour, size) == ("Halden", "Indigo", "9' x 12'"):  # a digit lost: 612.40 becomes 61.24
            row[6] = f"{cents(cost / 10):.2f}"
        if (name, colour, size) == ("Pellam", "Brick", "8' x 10'"):
            row[5] = row[6] = "CALL"
        if (name, colour, size) == ("Corvane", "Onyx", "5' x 8'"):  # MAP typed with one zero too many
            row[7] = f"{floor * 10:,.2f}" if floor else ""
        out.append(row)
        if (name, colour, size) == ("Wexcombe", "Teal", "8' x 10'"):
            again = [*row]
            again[6] = f"{cost + 21:,.2f}"
            out.append(again)
    for i, size in enumerate(["5' x 8'", "8' x 10'"]):
        out.append([f"TAR-1{i + 3}01", f"Tarn Fog rug {size}", "Tarn", size, "1", f"{110 + i * 95}.40",
                    f"{125 + i * 108}.00", "", f"{375 + i * 324}.00", f"8400127{len(out):05d}"])
    return _square(out)


def _rug_november() -> Grid:
    vendor, october = _rugs()
    out = [["FENNWICK RUG MILL"], ["Price list, effective November 1"], RUG_HEADER]
    for p in vendor.products:
        cost, carton, size, name, _ = october[p.sku]
        if name in ("Marlow", "Tessel") or p.sku in ("97E05", "970E4"):
            continue
        if name in ("Wexcombe", "Oriel"):
            cost = cents(cost * D("1.03"))
        out.append(_rug_line(p, cost, carton, size, len(out), cents(p.map * D("1.04")) if p.map else None))
    return _square(out)


@lru_cache(maxsize=1)
def _lamps() -> tuple[SampleVendor, Grid]:
    rng = random.Random(77)
    terms = Terms(D("1.90"))
    products = []
    out = [["SKU", "Product name", "Finish", "Wholesale", "MAP", "Case pack"]]
    kinds = [("table lamp", 48, "7.00"), ("floor lamp", 92, "16.00"), ("pendant", 64, "9.00"), ("sconce", 38, "5.50")]
    for f, family in enumerate(["Arlen", "Bexley Arc", "Corrie", "Dunmore", "Elstead", "Farrow Dome", "Gable"]):
        for k, (kind, base, freight) in enumerate(kinds):
            for finish in ("Brass", "Black", "Nickel"):
                cost = D(str(round(base * rng.uniform(0.8, 1.5)))) + D("0.50")
                floor = cents(cost * 2) if f % 2 == 0 else None
                sku = f"OL{f + 1}{k + 1}-{finish[:2].upper()}"
                price = price_steps(cost, 1, D(freight), floor, family, terms).price
                products.append(Product(sku, f"{family} {kind}, {finish.lower()}", family, cost, D(freight), floor,
                                        price, max(0, int(rng.gauss(7, 3)))))
                new = cents(cost * D("1.03")) if family in ("Corrie", "Dunmore") else cost
                out.append([sku, products[-1].name, finish, f"{new:.2f}", f"{floor:.2f}" if floor else "", "1"])
    return SampleVendor("orsbeck", "Orsbeck Lighting", terms, "Wholesale", {}, products), out


def _square(rows: Grid) -> Grid:
    width = max(map(len, rows))
    return [r + [""] * (width - len(r)) for r in rows]


@lru_cache(maxsize=1)
def vendors() -> dict[str, SampleVendor]:
    return {v.key: v for v in (_rugs()[0], _lamps()[0])}


@lru_cache(maxsize=1)
def files() -> dict[str, SampleFile]:
    return {f.id: f for f in (
        SampleFile("rugs-october", "fennwick", "Rugs, October", "Fennwick price list OCT.csv", _rug_october(), EMAIL),
        SampleFile("rugs-november", "fennwick", "Rugs, November", "Fennwick price list NOV.csv", _rug_november()),
        SampleFile("lamps-october", "orsbeck", "Lighting, October", "orsbeck_wholesale_10.csv", _lamps()[1]),
    )}


def as_csv(grid: Grid) -> str:
    out = io.StringIO()
    csv.writer(out).writerows(grid)
    return out.getvalue()
