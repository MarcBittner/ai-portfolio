"""Readiness checks, confirmed fixes, metric definitions and the go-live decision. All state is rebuilt per request."""

import sqlite3

from .records import ROWS, SCHEMA

KEY = "lower(replace(replace({}, '-', ''), ' ', ''))"

CHECKS = [
    {
        "id": "duplicate-part",
        "title": "One part, two numbers",
        "severity": "blocker",
        "sql": f"SELECT a.part_no AS keep, b.part_no AS duplicate, b.source FROM parts a JOIN parts b\n"
               f"  ON {KEY.format('a.part_no')} = {KEY.format('b.part_no')} AND a.source = 'ERP' AND b.source <> 'ERP'",
    },
    {
        "id": "unknown-component",
        "title": "BOM calls for a part nobody has set up",
        "severity": "blocker",
        "sql": "SELECT b.parent, b.child, b.qty FROM bom b LEFT JOIN parts p ON p.part_no = b.child\n"
               "  WHERE p.part_no IS NULL",
    },
    {
        "id": "unit-mismatch",
        "title": "BOM unit differs from the stocking unit",
        "severity": "blocker",
        "sql": "SELECT b.parent, b.child, b.qty, b.uom AS bom_unit, p.uom AS stock_unit FROM bom b\n"
               "  JOIN parts p ON p.part_no = b.child WHERE b.uom <> p.uom",
    },
    {
        "id": "no-routing",
        "title": "Made part with no routing",
        "severity": "blocker",
        "sql": "SELECT p.part_no, p.description FROM parts p WHERE p.kind = 'make'\n"
               "  AND NOT EXISTS (SELECT 1 FROM routings r WHERE r.part_no = p.part_no)",
    },
    {
        "id": "work-center",
        "title": "Routing step at a work center that does not exist",
        "severity": "blocker",
        "sql": "SELECT r.part_no, r.step, r.work_center FROM routings r\n"
               "  LEFT JOIN work_centers w ON w.name = r.work_center WHERE w.name IS NULL",
    },
    {
        "id": "revision",
        "title": "Floor builds to an older drawing revision",
        "severity": "blocker",
        "sql": "SELECT w.wo, w.part_no, w.built_to_revision, d.revision AS released FROM work_orders w\n"
               "  JOIN drawings d ON d.part_no = w.part_no WHERE d.revision <> w.built_to_revision",
    },
    {
        "id": "unknown-supplier",
        "title": "Open order to a supplier that is not on the list",
        "severity": "warning",
        "sql": "SELECT o.po, o.supplier, o.part_no FROM purchase_orders o\n"
               "  LEFT JOIN suppliers s ON s.name = o.supplier WHERE s.name IS NULL",
    },
    {
        "id": "count",
        "title": "Stock count disagrees with the system by over 2%",
        "severity": "blocker",
        "sql": "SELECT part_no, system_qty, counted_qty FROM inventory\n"
               "  WHERE abs(system_qty - counted_qty) > 0.02 * system_qty",
    },
]

# Each fix needs a named person on the floor to confirm it before it is loaded.
FIXES = {
    "duplicate-part": {
        "who": "Stockroom lead", "label": "Merge the sheet's number into the ERP part",
        "why": "Same O-ring, typed by hand on the stockroom sheet.",
        "sql": ["DELETE FROM parts WHERE part_no = 'or 014'"],
    },
    "unknown-component": {
        "who": "Assembly cell lead", "label": "Set up PL-009, the end plug, as a bought part",
        "why": "It sits in a bin at the bench and was never given an item record.",
        "sql": ["INSERT INTO parts VALUES ('PL-009', 'End plug', 'buy', 'ea', 'A', 'floor walk')"],
    },
    "unit-mismatch": {
        "who": "Machinist and buyer", "label": "Convert 0.75 ft of bar to 9 in on the BOM",
        "why": "Bar is bought and counted in inches. The platform cannot convert units on a BOM line yet.",
        "sql": [
            "UPDATE bom SET qty = qty * 12, uom = 'in' WHERE child = 'AL-BAR' AND uom = 'ft'",
            "INSERT INTO issues VALUES ('BOM lines need unit conversion', 'P2', "
            "'UPDATE bom SET qty = qty * 12, uom = ''in'' WHERE uom = ''ft''')",
        ],
    },
    "no-routing": {
        "who": "Lathe operator", "label": "Load the sleeve routing from the paper traveller",
        "why": "The operator has run it for years from a taped-up card: turn, then hone.",
        "sql": [
            "INSERT INTO routings VALUES ('SL-330', 10, 'CNC lathe', 14)",
            "INSERT INTO routings VALUES ('SL-330', 20, 'Hone', 9)",
            "INSERT INTO work_centers VALUES ('CNC lathe')",
            "INSERT INTO work_centers VALUES ('Hone')",
        ],
    },
    "work-center": {
        "who": "Production manager", "label": "Create the Deburr work center",
        "why": "Deburr is a real bench that the old system booked as overhead.",
        "sql": ["INSERT INTO work_centers VALUES ('Deburr')"],
    },
    "revision": {
        "who": "Quality engineer", "label": "Hold WO-502 and reissue it at revision C",
        "why": "Engineering released C; the traveller on the floor still says B.",
        "sql": [
            "UPDATE work_orders SET built_to_revision = 'C' WHERE wo = 'WO-502'",
            "UPDATE parts SET revision = 'C' WHERE part_no = 'BD-210'",
        ],
    },
    "unknown-supplier": {
        "who": "Buyer", "label": "Point PO-7002 at Cobalt Seal Co",
        "why": "Same vendor, spelled two ways.",
        "sql": ["UPDATE purchase_orders SET supplier = 'Cobalt Seal Co' WHERE po = 'PO-7002'"],
    },
    "count": {
        "who": "Stockroom lead", "label": "Accept the recount of O-rings: 410",
        "why": "Two bags had been issued to the floor without a transaction.",
        "sql": ["UPDATE inventory SET system_qty = counted_qty WHERE part_no = 'OR-014'"],
    },
}

METRICS = [
    {
        "name": "On-time delivery",
        "factory_rule": "shipped by the latest promise date, part shipments count",
        "common_rule": "shipped in full by the first promise date",
        "unit": "%",
        "factory_sql": "SELECT 100.0 * sum(ship_date <= last_promise) / count(*) FROM shipments",
        "common_sql": "SELECT 100.0 * sum(ship_date <= first_promise AND shipped >= ordered) / count(*) FROM shipments",
    },
    {
        "name": "Quality yield",
        "factory_rule": "units good after rework",
        "common_rule": "units good the first time",
        "unit": "%",
        "factory_sql": "SELECT 100.0 * sum(passed_after_rework) / sum(started) FROM inspections",
        "common_sql": "SELECT 100.0 * sum(passed_first) / sum(started) FROM inspections",
    },
    {
        "name": "Safety",
        "factory_rule": "lost-time injuries this quarter",
        "common_rule": "recordable injuries per 200,000 hours worked",
        "unit": "",
        "factory_sql": "SELECT count(*) FROM safety WHERE kind = 'lost time'",
        "common_sql": "SELECT count(*) * 200000.0 / (SELECT sum(worked) FROM hours) FROM safety "
                      "WHERE kind IN ('recordable', 'lost time')",
    },
]


def load(applied: list[str]) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    for table, rows in ROWS.items():
        db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(rows[0]))})", rows)
    for check_id, fix in FIXES.items():
        if check_id in applied:
            for statement in fix["sql"]:
                db.execute(statement)
    return db


def assess(applied: list[str]) -> dict:
    db = load(applied)
    checks = []
    for check in CHECKS:
        rows = [dict(r) for r in db.execute(check["sql"])]
        fix = FIXES[check["id"]]
        checks.append({**check, "rows": rows, "confirmed": check["id"] in applied,
                       "fix": {k: fix[k] for k in ("who", "label", "why")}})
    blockers = sum(1 for c in checks if c["rows"] and c["severity"] == "blocker")
    warnings = sum(1 for c in checks if c["rows"] and c["severity"] == "warning")
    issues = [dict(r) for r in db.execute("SELECT * FROM issues")]
    result = {"decision": "no-go" if blockers else "go", "blockers": blockers, "warnings": warnings,
              "checks": checks, "issues": issues}
    result["note"] = note(result)
    db.close()
    return result


def metrics() -> list[dict]:
    db = load([])
    out = []
    for m in METRICS:
        values = {}
        for side in ("factory", "common"):
            values[f"{side}_value"] = round(db.execute(m[f"{side}_sql"]).fetchone()[0], 1)
        out.append({**m, **values})
    db.close()
    return out


def note(result: dict) -> str:
    lines = [f"Go-live note, Plant 2: {result['decision'].upper()}",
             f"{result['blockers']} blockers, {result['warnings']} warnings open."]
    for c in result["checks"]:
        if c["rows"]:
            lines.append(f"- OPEN ({c['severity']}) {c['title']}: {c['fix']['who']} to confirm")
        elif c["confirmed"]:
            lines.append(f"- done: {c['fix']['label']} (confirmed by {c['fix']['who']})")
    for i in result["issues"]:
        lines.append(f"- for the software team ({i['priority']}): {i['title']}. Workaround: {i['workaround']}")
    return "\n".join(lines)
