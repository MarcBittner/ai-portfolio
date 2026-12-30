"""Runs the SQL models in order on an in-memory SQLite, then the data checks. A failed blocking check stops the send."""

import hashlib
import re
import sqlite3
from pathlib import Path

from . import data

MODELS = ["stg_receipts", "stg_invoice_lines", "int_received", "fct_three_way_match"]
SQL = {m: (Path(__file__).parent / "models" / f"{m}.sql").read_text() for m in MODELS}

RAW = {
    "raw_po_lines": ("po_number text, line int, supplier text, part text, qty_ordered int, unit_price_cents int",
                     data.PO_LINES),
    "raw_receipts": ("receipt_id text, po_number text, line int, qty_received int, qty_rejected int, received_on text, "
                     + "sync_batch int", data.RECEIPTS),
    "raw_invoice_lines": ("invoice_no text, vendor text, po_ref text, line int, qty_billed int, unit_price_cents int",
                          data.INVOICE_LINES),
}

# name, severity, what it means, query returning the offending keys
CHECKS = [
    ("receipt_id_unique", "block", "Each goods receipt is loaded once",
     "select receipt_id from stg_receipts group by receipt_id having count(*) > 1 order by 1"),
    ("po_number_shape", "block", "Each invoice line carries a PO number the system can read",
     "select distinct invoice_no || ' says ' || po_ref from stg_invoice_lines "
     + "where po_number not glob 'PO-[0-9][0-9][0-9][0-9]' order by 1"),
    ("receipt_within_order", "block", "Nothing is received beyond what was ordered",
     "select r.po_number || ' line ' || r.line from int_received r join raw_po_lines p "
     + "using (po_number, line) where r.qty_accepted > p.qty_ordered order by 1"),
    ("invoice_has_po", "warn", "Each invoice points at a purchase order we hold",
     "select distinct invoice_no from fct_three_way_match where status = 'no_po' order by 1"),
]

REASONS = {
    "matched": "Order, receipt and invoice agree.",
    "no_po": "No purchase order line with this number.",
    "wrong_vendor": "The invoice is from another supplier than the order.",
    "billed_over_order": "Billed more than was ordered, counting earlier invoices. Possibly billed twice.",
    "not_received": "Billed, but nothing has been received.",
    "billed_over_received": "Billed more than was received and passed inspection.",
    "price_over": "Unit price is above the order price by more than the tolerance.",
}


def compile_model(name: str, variables: dict[str, int]) -> str:
    """The part of dbt's templating these models use: ref, source and var."""
    sql = re.sub(r"\{\{\s*(?:ref|source)\('(\w+)'\)\s*\}\}", r"\1", SQL[name])
    return re.sub(r"\{\{\s*var\('(\w+)'\)\s*\}\}", lambda m: str(int(variables[m[1]])), sql)


def run(dedupe: bool, normalise: bool, tolerance_pct: float, extra_invoices: list[tuple] | None = None) -> dict:
    variables = {"dedupe": dedupe, "normalise": normalise, "tolerance_permille": round(tolerance_pct * 10)}
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    try:
        for table, (columns, rows) in RAW.items():
            if table == "raw_invoice_lines" and extra_invoices is not None:
                rows = extra_invoices
            db.execute(f"create table {table} ({columns})")
            db.executemany(f"insert into {table} values ({','.join('?' * (columns.count(',') + 1))})", rows)
        for model in MODELS:
            db.execute(f"create table {model} as {compile_model(model, variables)}")
        checks = []
        for name, severity, meaning, query in CHECKS:
            bad = [r[0] for r in db.execute(query)]
            checks.append({"name": name, "severity": severity, "meaning": meaning, "passed": not bad, "rows": bad})
        lines = [dict(r) for r in db.execute("select * from fct_three_way_match order by invoice_no, line")]
        counts = {t: db.execute(f"select count(*) from {t}").fetchone()[0] for t in [*RAW, *MODELS]}
    finally:
        db.close()
    for line in lines:
        line["reason"] = REASONS[line["status"]]
    return {"lines": lines, "invoices": invoices(lines), "checks": checks, "rows": counts,
            "blocked": any(c["severity"] == "block" and not c["passed"] for c in checks)}


def invoices(lines: list[dict]) -> list[dict]:
    """An invoice is paid whole or not at all, so one bad line holds it."""
    found: dict[tuple, dict] = {}
    for line in lines:
        inv = found.setdefault((line["vendor"], line["invoice_no"]), {
            "invoice_no": line["invoice_no"], "vendor": line["vendor"], "amount_cents": 0, "matched": True})
        inv["amount_cents"] += line["amount_cents"]
        inv["matched"] &= line["status"] == "matched"
    return list(found.values())


def payload(result: dict, already_sent: set[str]) -> dict:
    """What would go to the payments platform. The key comes from the invoice itself, so a retry sends nothing twice."""
    if result["blocked"]:
        return {"sent": [], "skipped": 0, "refused": "A blocking data check failed. Nothing was sent."}
    sent, skipped = [], 0
    for inv in result["invoices"]:
        if not inv["matched"]:
            continue
        identity = f"{inv['vendor']}|{inv['invoice_no']}|{inv['amount_cents']}"
        key = hashlib.sha256(identity.encode()).hexdigest()[:16]
        if key in already_sent:
            skipped += 1
        else:
            sent.append({"idempotency_key": key, "vendor": inv["vendor"], "invoice_no": inv["invoice_no"],
                         "amount_cents": inv["amount_cents"], "status": "approved_to_pay"})
    return {"sent": sent, "skipped": skipped, "refused": None}
