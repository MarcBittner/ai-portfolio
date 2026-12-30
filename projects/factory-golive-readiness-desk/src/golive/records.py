"""The invented factory's records, as its systems and spreadsheets hold them."""

SCHEMA = """
CREATE TABLE parts(part_no TEXT, description TEXT, kind TEXT, uom TEXT, revision TEXT, source TEXT);
CREATE TABLE drawings(part_no TEXT, revision TEXT);
CREATE TABLE bom(parent TEXT, child TEXT, qty REAL, uom TEXT);
CREATE TABLE routings(part_no TEXT, step INTEGER, work_center TEXT, minutes REAL);
CREATE TABLE work_centers(name TEXT);
CREATE TABLE suppliers(name TEXT);
CREATE TABLE purchase_orders(po TEXT, supplier TEXT, part_no TEXT, qty REAL);
CREATE TABLE work_orders(wo TEXT, part_no TEXT, qty REAL, built_to_revision TEXT);
CREATE TABLE inventory(part_no TEXT, system_qty REAL, counted_qty REAL);
CREATE TABLE issues(title TEXT, priority TEXT, workaround TEXT);
CREATE TABLE shipments(line TEXT, ordered REAL, shipped REAL, first_promise TEXT, last_promise TEXT, ship_date TEXT);
CREATE TABLE inspections(lot TEXT, started INTEGER, passed_first INTEGER, passed_after_rework INTEGER);
CREATE TABLE safety(day TEXT, kind TEXT);
CREATE TABLE hours(month TEXT, worked REAL);
"""

ROWS = {
    "parts": [
        ("HB-100", "Hydraulic block assembly", "make", "ea", "C", "ERP"),
        ("BD-210", "Block body, machined", "make", "ea", "B", "ERP"),
        ("SL-330", "Spool sleeve", "make", "ea", "A", "ERP"),
        ("OR-014", "O-ring, 14 mm", "buy", "ea", "A", "ERP"),
        ("or 014", "Oring 14mm", "buy", "ea", "A", "stockroom sheet"),
        ("AL-BAR", "7075 aluminium bar", "buy", "in", "A", "ERP"),
        ("SP-050", "Return spring", "buy", "ea", "A", "ERP"),
        ("FT-120", "Port fitting", "buy", "ea", "A", "ERP"),
    ],
    "drawings": [("HB-100", "C"), ("BD-210", "C"), ("SL-330", "A")],
    "bom": [
        ("HB-100", "BD-210", 1, "ea"),
        ("HB-100", "SL-330", 2, "ea"),
        ("HB-100", "OR-014", 4, "ea"),
        ("HB-100", "SP-050", 2, "ea"),
        ("HB-100", "PL-009", 1, "ea"),
        ("BD-210", "AL-BAR", 0.75, "ft"),
    ],
    "routings": [
        ("HB-100", 10, "Assembly bench", 35),
        ("HB-100", 20, "Pressure test", 20),
        ("BD-210", 10, "5-axis mill", 48),
        ("BD-210", 20, "Deburr", 12),
    ],
    "work_centers": [("Assembly bench",), ("Pressure test",), ("5-axis mill",)],
    "suppliers": [("Ridgeline Metals",), ("Cobalt Seal Co",), ("Harbor Spring Works",)],
    "purchase_orders": [
        ("PO-7001", "Ridgeline Metals", "AL-BAR", 480),
        ("PO-7002", "Cobalt Seal Company", "OR-014", 500),
        ("PO-7003", "Harbor Spring Works", "SP-050", 200),
    ],
    "work_orders": [("WO-501", "HB-100", 12, "C"), ("WO-502", "BD-210", 20, "B")],
    "inventory": [("OR-014", 620, 410), ("SP-050", 96, 96), ("FT-120", 40, 40), ("AL-BAR", 300, 300)],
    "shipments": [
        ("SO-1/1", 10, 10, "2026-11-06", "2026-11-06", "2026-11-05"),
        ("SO-1/2", 6, 6, "2026-11-06", "2026-11-20", "2026-11-18"),
        ("SO-2/1", 8, 5, "2026-11-13", "2026-11-13", "2026-11-12"),
        ("SO-3/1", 4, 4, "2026-11-20", "2026-12-04", "2026-12-03"),
        ("SO-4/1", 12, 12, "2026-12-04", "2026-12-04", "2026-12-04"),
        ("SO-5/1", 5, 5, "2026-12-11", "2026-12-11", "2026-12-15"),
        ("SO-6/1", 9, 9, "2026-12-11", "2026-12-18", "2026-12-17"),
        ("SO-7/1", 3, 3, "2026-12-18", "2026-12-18", "2026-12-16"),
    ],
    "inspections": [("L-1", 40, 33, 39), ("L-2", 25, 24, 25), ("L-3", 60, 48, 57), ("L-4", 30, 27, 30)],
    "safety": [("2026-10-14", "first aid"), ("2026-11-02", "recordable"), ("2026-11-19", "near miss"),
               ("2026-12-09", "recordable")],
    "hours": [("2026-10", 9800), ("2026-11", 9100), ("2026-12", 8600)],
}
