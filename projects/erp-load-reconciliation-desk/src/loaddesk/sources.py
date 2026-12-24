"""Invented source data: an ERP invoice export (CSV), CRM accounts (API JSON) and the ledger's monthly totals."""
import csv
import io
import json
from datetime import date, timedelta
from decimal import Decimal

ACCOUNTS = [
    ("C001", "Harbor Supply", "Manufacturing", "East"),
    ("C002", "Juniper Foods", "Food and beverage", "South"),
    ("C003", "Kestrel Medical", "Healthcare", "East"),
    ("C004", "Lakeside Builders", "Construction", "Midwest"),
    ("C005", "Meridian Freight", "Logistics", "South"),
    ("C006", "Northgate Schools", "Education", "West"),
]
NEW_CUSTOMER = ("C007", "Oakfield Clinics", "Healthcare", "West")
ITEMS = [("Advisory hours", "185.00"), ("Software licence", "1240.00"), ("Support plan", "430.00")]
HEADER = ["invoice_id", "line_no", "doc_type", "customer_id", "invoice_date", "item", "qty",
          "amount", "updated_at"]

NIGHTS = [
    {"id": "mon", "label": "Monday: normal load", "note": "The usual files arrive."},
    {"id": "tue", "label": "Tuesday: export sent twice",
     "note": "The ERP job re-ran and appended part of the file again."},
    {"id": "wed", "label": "Wednesday: credit memos",
     "note": "Finance issued credit memos. The ERP exports them as positive numbers."},
    {"id": "thu", "label": "Thursday: customer missing in CRM",
     "note": "A new customer was billed before anyone created the CRM account."},
    {"id": "fri", "label": "Friday: export layout changed",
     "note": "An ERP upgrade renamed the amount column to net_amount."},
]


def _base_rows():
    rows = []
    for i in range(36):
        cust = ACCOUNTS[(i * 5) % 6][0]
        day = date(2026, 9, 3) + timedelta(days=i * 2 + i % 3)
        for line in range(1, 2 + i % 2):
            item, price = ITEMS[(i + line) % 3]
            qty = 1 + (i * 3 + line) % 6
            rows.append([f"INV-{1001 + i}", line, "Invoice", cust, day.isoformat(), item, qty,
                         str(Decimal(price) * qty), f"{day.isoformat()} 18:00:00"])
    return rows


def _extra(night):
    """Rows that are real business on top of the base file."""
    if night == "wed":
        return [[f"CM-{n}", 1, "CreditMemo", c, d, "Advisory hours", 1, a, f"{d} 18:00:00"]
                for n, c, d, a in (("201", "C002", "2026-10-06", "740.00"),
                                   ("202", "C004", "2026-11-04", "1240.00"))]
    if night == "thu":
        c = NEW_CUSTOMER[0]
        return [["INV-1101", n, "Invoice", c, "2026-11-12", item, q, str(Decimal(p) * q),
                 "2026-11-12 18:00:00"]
                for n, (item, p), q in ((1, ITEMS[1], 3), (2, ITEMS[0], 8))]
    return []


def erp_csv(night):
    rows = _base_rows() + _extra(night)
    if night == "tue":
        for r in _base_rows()[:9]:
            rows.append(r[:-1] + [r[4] + " 23:30:00"])
    header = list(HEADER)
    if night == "fri":
        header[header.index("amount")] = "net_amount"
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return out.getvalue()


def crm_json(night):
    return json.dumps({"accounts": [dict(zip(("account_id", "name", "industry", "region"), a))
                                    for a in ACCOUNTS]})


def ledger_totals(night):
    """What the ERP general ledger says was earned each month, independent of the invoice export."""
    totals = {}
    for r in _base_rows() + _extra(night):
        sign = -1 if r[2] == "CreditMemo" else 1
        month = r[4][:7]
        totals[month] = totals.get(month, Decimal(0)) + sign * Decimal(r[7])
    return sorted(totals.items())
