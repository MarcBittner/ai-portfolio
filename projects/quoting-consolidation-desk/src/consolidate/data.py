"""Invented quoting engines, their rules and their past quotes."""

from __future__ import annotations

from dataclasses import dataclass

MATERIALS = {"aluminium": 7.0, "steel": 4.0, "stainless": 9.0, "titanium": 38.0, "nylon": 12.0}
HOURLY_RATE = 95.0


@dataclass(frozen=True)
class Job:
    number: str
    product: str
    material: str
    weight_kg: float
    machine_hours: float
    quantity: int
    tolerance_um: int
    thickness_mm: float
    export_controlled: bool
    revision: str
    material_cert: bool


@dataclass(frozen=True)
class Product:
    key: str
    name: str
    what: str
    age_years: int
    team: str
    team_estimate_days: int


@dataclass(frozen=True)
class Rule:
    """Something a legacy engine does that the unified platform does not yet do."""

    key: str
    product: str
    kind: str  # "price" or "handoff"
    title: str
    detail: str
    source: str
    written_down: bool
    days: int
    factor: float = 1.0
    add: float = 0.0
    field: str = ""


PRODUCTS = (
    Product("machining", "Machining quoter", "Quotes milled and turned parts", 19, "UK", 6),
    Product("sheet", "Sheet metal quoter", "Quotes cut and bent sheet parts", 11, "US", 9),
    Product("additive", "Additive quoter", "Quotes printed parts", 4, "India", 5),
)

RULES = (
    Rule("ti-wear", "machining", "price", "Titanium tool wear",
         "Titanium jobs carry 18% extra for tool wear.", "Quote.bas line 412, no comment", False, 3, factor=1.18),
    Rule("tight-tol", "machining", "price", "Tight tolerance inspection",
         "Tolerance of 25 µm or tighter adds a 240 inspection charge.",
         "Stored procedure usp_Price, branch 7", False, 4, add=240.0),
    Rule("min-lot", "machining", "price", "Small lot set-up",
         "Fewer than 5 parts adds a 150 set-up charge.", "Pricing manual, section 3", True, 1, add=150.0),
    Rule("m-rev", "machining", "handoff", "Drawing revision to the shop",
         "The work order carries the drawing revision.", "Nightly export script, column 14", False, 2,
         field="revision"),
    Rule("m-itar", "machining", "handoff", "Export control flag to the shop",
         "Export-controlled work is marked so only cleared staff can open it.",
         "Export script, set by hand-written trigger", False, 5, field="export_controlled"),
    Rule("thick", "sheet", "price", "Thick plate bending",
         "Plate over 6 mm costs 12% more to bend.", "bend_rates.xlsx, tab 'old'", False, 3, factor=1.12),
    Rule("repeat", "sheet", "price", "Volume break",
         "100 parts or more earns a 7% discount.", "Sales policy, published", True, 1, factor=0.93),
    Rule("s-cert", "sheet", "handoff", "Material certificate to the shop",
         "Jobs that need a mill certificate say so on the work order.",
         "ERP connector, custom field UDF_02", False, 4, field="material_cert"),
    Rule("nylon-dry", "additive", "price", "Nylon drying",
         "Nylon adds an 85 powder drying charge.", "Operator habit, typed into notes", False, 2, add=85.0),
    Rule("a-rev", "additive", "handoff", "Model revision to the printer",
         "The build job names the model revision.", "Print queue plugin", True, 1, field="revision"),
)

HANDOFF_LABELS = {
    "revision": "drawing revision",
    "export_controlled": "export control flag",
    "material_cert": "material certificate",
}


def _jobs() -> tuple[Job, ...]:
    mats = {
        "machining": ("aluminium", "titanium", "stainless", "steel"),
        "sheet": ("steel", "aluminium", "stainless"),
        "additive": ("nylon", "aluminium", "titanium"),
    }
    qtys = (2, 4, 12, 30, 80, 150, 9, 3)
    tols = (100, 25, 50, 10, 125, 75)
    out: list[Job] = []
    for p_index, product in enumerate(PRODUCTS):
        for i in range(24):
            n = i + p_index * 5
            out.append(Job(
                number=f"{product.key[0].upper()}-{1040 + i}",
                product=product.key,
                material=mats[product.key][n % len(mats[product.key])],
                weight_kg=round(0.4 + (n * 7 % 23) * 0.35, 2),
                machine_hours=round(0.5 + (n * 5 % 17) * 0.4, 2),
                quantity=qtys[n % len(qtys)],
                tolerance_um=tols[n % len(tols)],
                thickness_mm=(2, 3, 8, 5, 12, 1.5, 4)[n % 7],
                export_controlled=n % 8 == 3,
                revision="ABCD"[n % 4],
                material_cert=n % 5 == 1,
            ))
    return tuple(out)


JOBS = _jobs()
