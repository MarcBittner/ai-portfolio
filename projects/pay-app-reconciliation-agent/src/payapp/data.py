"""Synthetic project: one HVAC subcontract, its budget, approved change orders, ERP ledger."""

from dataclasses import dataclass

RETAINAGE_PCT = 10
CONTRACT = "SC-23-0412"
PERIOD_END = "2026-10-31"


@dataclass(frozen=True)
class BudgetLine:
    code: str
    name: str
    keywords: str
    scheduled: int
    prev: int
    this: int
    stored: int


def usd(c: int) -> str:
    return f"{'-' if c < 0 else ''}{abs(c) // 100:,}.{abs(c) % 100:02d}"


def cents(s: str) -> int:
    s = s.replace("$", "").replace(",", "").strip()
    neg = s.startswith("(") or s.startswith("-")
    s = s.strip("()-")
    whole, _, frac = s.partition(".")
    v = int(whole or "0") * 100 + int((frac + "00")[:2])
    return -v if neg else v


def _d(x: int) -> int:
    return x * 100


BUDGET = [
    BudgetLine("23 05 00", "Mobilization and common work results",
               "mobilization general conditions bonds permits submittals common", _d(24000), _d(24000), 0, 0),
    BudgetLine("23 07 00", "HVAC insulation",
               "insulation duct wrap pipe jacket thermal", _d(36000), _d(18000), _d(9000), 0),
    BudgetLine("23 31 00", "Ductwork and accessories",
               "sheet metal ductwork duct dampers fittings hangers", _d(118000), _d(70800), _d(23600), 0),
    BudgetLine("23 36 00", "Air terminal units (VAV boxes)",
               "vav terminal boxes reheat air terminal units", _d(62000), _d(31000), _d(12400), 0),
    BudgetLine("23 73 00", "Indoor air handling units",
               "air handling unit ahu coils fan indoor mechanical room", _d(96000), _d(76800), _d(9600), 0),
    BudgetLine("23 81 00", "Packaged rooftop and split-system units",
               "rooftop unit rtu split system condenser packaged roof", _d(54000), 0, 0, _d(21600)),
    BudgetLine("23 09 00", "HVAC controls and BAS integration",
               "controls bas ddc sensors programming graphics integration bacnet", _d(48000), _d(14400), _d(9600), 0),
    BudgetLine("23 05 93", "Testing, adjusting and balancing",
               "testing adjusting balancing tab air flow report", _d(22000), 0, 0, 0),
    BudgetLine("01 77 00", "Closeout and commissioning",
               "closeout commissioning startup training manuals warranty as-built", _d(20000), 0, 0, 0),
]
BY_CODE = {b.code: b for b in BUDGET}

CHANGE_ORDERS = {
    "CO-01": {"desc": "Corridor duct reroute", "amount": _d(18500), "status": "approved",
              "code": "23 31 00", "prev": _d(9250), "this": _d(9250)},
    "CO-02": {"desc": "Six additional VAV boxes", "amount": _d(7250), "status": "approved",
              "code": "23 36 00", "prev": 0, "this": _d(3625)},
    "CO-03": {"desc": "Added controls points", "amount": _d(12000), "status": "pending",
              "code": "23 09 00", "prev": 0, "this": 0},
}


def completed(prev: int, this: int, stored: int) -> int:
    return prev + this + stored


def erp_ledger() -> dict:
    """What the ERP (system of record) says was billed and paid through pay app 3."""
    lines = {b.code: b.prev for b in BUDGET}
    for co in CHANGE_ORDERS.values():
        lines[co["code"]] = lines.get(co["code"], 0) + co["prev"]
    billed = sum(lines.values())
    held = billed * RETAINAGE_PCT // 100
    return {"billed_by_code": lines, "billed": billed, "retainage_held": held,
            "paid_net": billed - held, "pay_apps_paid": 3}


ERP = erp_ledger()
