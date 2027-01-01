"""Made-up reference data of a made-up medical device distributor, and the sample mails."""

from decimal import Decimal

# sku: (description, pieces in a box, current agreed price per box)
CATALOG = {
    "NX-100": ("IV start kit", 10, "18.40"),
    "NX-110": ("Extension set 20 cm", 10, "15.10"),
    "NX-200": ("Syringe 10 mL luer lock", 100, "21.50"),
    "NX-210": ("Safety needle 22 gauge", 100, "27.90"),
    "NX-300": ("Gauze pad sterile 4x4 in", 10, "22.00"),
    "NX-310": ("Transparent film dressing", 10, "12.60"),
    "NX-400": ("Urinary catheter tray 16 Fr", 10, "94.00"),
    "NX-410": ("Drainage bag 2000 mL", 10, "36.50"),
    "NX-500": ("Suction canister 1200 mL", 10, "41.00"),
    "NX-510": ("Suction handle rigid tip", 10, "16.80"),
    "NX-600": ("Pulse oximeter sensor adult", 10, "73.00"),
    "NX-610": ("ECG electrode pouch", 10, "9.30"),
}
STOCK_BOXES = {sku: 60 if pack == 10 else 30 for sku, (_, pack, _) in CATALOG.items()}
INITIAL_STOCK = {sku: STOCK_BOXES[sku] * CATALOG[sku][1] for sku in CATALOG}

CUSTOMERS = {
    "H1": "Bramble Hill Hospital",
    "H2": "Quarry Lake Medical Center",
    "H3": "Saltmarsh District Hospital",
    "H4": "Copperfield Childrens Hospital",
    "H5": "Juniper Ridge Clinic",
    "H6": "Tern Bay General Hospital",
}

# The customer's own item numbers, mapped to ours.
XREF = {"H2": {f"QL-7{i:03d}": sku for i, sku in enumerate(CATALOG, start=1)}}

OLD_PERIOD = ("2025-01-01", "2026-03-31")
NEW_PERIOD = ("2026-04-01", "2027-12-31")
PRICE_RISE = Decimal("0.90")


def agreement(customer: str, sku: str) -> list[tuple[str, str, Decimal]]:
    """Agreed box prices of one customer for one item: (valid from, valid to, price)."""
    now = Decimal(CATALOG[sku][2])
    return [(*OLD_PERIOD, now - PRICE_RISE), (*NEW_PERIOD, now)]


def agreed_box_price(customer: str, sku: str, day: str) -> tuple[Decimal, str, str] | None:
    for start, end, price in agreement(customer, sku):
        if start <= day <= end:
            return price, start, end
    return None


def _line(item: str, qty: int, unit: str, price: str) -> list:
    return [item, qty, unit, price]


def _box(sku: str, qty: int, item: str | None = None) -> list:
    return _line(item or sku, qty, "BX", CATALOG[sku][2])


_M1 = [
    _box("NX-100", 12), _box("NX-200", 6), _box("NX-210", 4), _box("NX-300", 20), _box("NX-310", 8),
    _box("NX-400", 3), _line("NX-110", 10, "BX", "14.20"), _box("NX-410", 5), _box("NX-500", 5),
    _box("NX-510", 6), _box("NX-600", 2), _box("NX-610", 15),
]
_QL = {sku: own for own, sku in XREF["H2"].items()}
_M2 = [_box(s, q, _QL[s]) for s, q in (("NX-100", 10), ("NX-300", 15), ("NX-410", 4), ("NX-610", 20), ("NX-210", 3))]
_M4 = [list(line) for line in _M2]
_M4[1][1] = 25


def _order(layout, customer, po, day, lines, **extra) -> dict:
    return {"layout": layout, "customer": customer, "po": po, "date": day, "lines": lines, **extra}


# id -> (label in the list, order that the PDF is written from)
MAILS: dict[str, tuple[str, dict]] = {
    "m1": ("Bramble Hill, PO BH-4471: a table over two pages",
           _order("A", "H1", "BH-4471", "2026-12-30", _M1, rows_per_page=8)),
    "m2": ("Quarry Lake, PO QL-0913: the hospital's own item numbers",
           _order("B", "H2", "QL-0913", "2026-12-29", _M2)),
    "m3": ("Quarry Lake, PO QL-0913: the same mail, sent a second time",
           _order("B", "H2", "QL-0913", "2026-12-29", _M2)),
    "m4": ("Quarry Lake, PO QL-0913, revision 2: one quantity changed",
           _order("B", "H2", "QL-0913", "2026-12-29", _M4, revision=2)),
    "m5": ("Saltmarsh, PO SM-2208: asks for more than the stock",
           _order("C", "H3", "SM-2208", "2026-12-29",
                  [_box("NX-500", 80), _box("NX-510", 10), _box("NX-100", 5), _box("NX-310", 6)])),
    "m6": ("Copperfield, PO CF-5530: a scanned picture, no text",
           _order("A", "H4", "CF-5530", "2026-12-28",
                  [_box("NX-600", 4), _box("NX-610", 12), _box("NX-200", 5)], scanned=True)),
    "m7": ("Juniper Ridge, PO JR-0076: counts in pieces, one unknown number",
           _order("E", "H5", "JR-0076", "2026-12-31",
                  [_line("NX-300", 40, "EA", "2.20"), _line("NX-310", 25, "EA", "1.26"),
                   _box("NX-110", 4), _line("TL-500", 2, "BX", "31.00")])),
    "m8": ("Tern Bay, PO TB-3120: a letter, not a table",
           _order("F", "H6", "TB-3120", "2026-12-31", [_box("NX-100", 6), _box("NX-300", 9)])),
}
