"""The semantic layer: the only figures the assistant may state, each one defined in SQL over source rows."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

from .data import q


@dataclass
class Figure:
    key: str
    label: str
    value: float
    unit: str
    definition: str
    sql: str
    rows: list[dict] = field(default_factory=list)
    opening: int = 0

    def shown(self) -> str:
        if self.unit == "usd":
            sign = "-" if self.value < 0 else ""
            return f"{sign}${abs(self.value) / 100:,.0f}"
        if self.unit == "pct":
            return f"{self.value:.1f}%"
        return f"{self.value:.0f} days"

    def public(self) -> dict:
        d = asdict(self)
        d["shown"] = self.shown()
        d["row_count"] = len(self.rows)
        return d


def synced(client: str) -> date:
    return date.fromisoformat(q("SELECT synced FROM client WHERE id=?", client)[0]["synced"])


def last_full_month(client: str) -> tuple[str, str]:
    day = synced(client) + timedelta(days=1)
    end = day.replace(day=1) - timedelta(days=1)
    return end.replace(day=1).isoformat(), end.isoformat()


def prior_month(start: str) -> tuple[str, str]:
    end = date.fromisoformat(start) - timedelta(days=1)
    return end.replace(day=1).isoformat(), end.isoformat()


def months_back(client: str, n: int) -> tuple[str, str]:
    start, end = last_full_month(client)
    for _ in range(n - 1):
        start, _ = prior_month(start)
    return start, end


def revenue(client: str, start: str, end: str) -> Figure:
    sql = "SELECT id, customer AS who, issued AS day, cents FROM invoice WHERE client=? AND issued BETWEEN ? AND ? ORDER BY issued, id"
    rows = q(sql, client, start, end)
    return Figure("revenue", f"Sales invoiced {start} to {end}", sum(r["cents"] for r in rows), "usd",
                  "Sum of invoices by issue date. Not cash received.", sql, rows)


def spend(client: str, start: str, end: str, category: str = "") -> Figure:
    sql = ("SELECT id, payee AS who, day, cents FROM payment WHERE client=? AND day BETWEEN ? AND ? "
           "AND (?='' OR category=?) ORDER BY day, id")
    rows = q(sql, client, start, end, category, category)
    name = {"": "All payments", "payroll": "Payroll", "suppliers": "Supplier payments", "rent": "Rent", "debt": "Loan payments"}[category]
    return Figure(f"spend:{category}" if category else "spend", f"{name} {start} to {end}", sum(r["cents"] for r in rows), "usd",
                  "Sum of bank payments by payment date.", sql, rows)


def cash(client: str, on: str = "") -> Figure:
    on = on or synced(client).isoformat()
    sql = ("SELECT id, customer AS who, paid AS day, cents FROM invoice WHERE client=? AND paid<=? "
           "UNION ALL SELECT id, payee, day, -cents FROM payment WHERE client=? AND day<=? ORDER BY day, id")
    rows = q(sql, client, on, client, on)
    opening = q("SELECT cents FROM opening WHERE client=?", client)[0]["cents"]
    return Figure("cash", f"Cash balance on {on}", opening + sum(r["cents"] for r in rows), "usd",
                  "Opening balance plus receipts minus payments.", sql, rows, opening)


def overdue(client: str) -> Figure:
    on = synced(client).isoformat()
    sql = "SELECT id, customer AS who, due AS day, cents FROM invoice WHERE client=? AND paid IS NULL AND due<? ORDER BY due, id"
    rows = q(sql, client, on)
    return Figure("overdue", f"Overdue receivables on {on}", sum(r["cents"] for r in rows), "usd",
                  "Unpaid invoices past their due date.", sql, rows)


def concentration(client: str) -> Figure:
    start, end = months_back(client, 3)
    base = revenue(client, start, end)
    by: dict[str, int] = {}
    for r in base.rows:
        by[r["who"]] = by.get(r["who"], 0) + r["cents"]
    top, cents = max(by.items(), key=lambda kv: kv[1])
    return Figure("concentration", f"Largest customer ({top}), share of sales {start} to {end}", 100 * cents / base.value, "pct",
                  "Largest customer's invoices divided by all invoices, last three full months.", base.sql,
                  [r for r in base.rows if r["who"] == top])


def dso(client: str) -> Figure:
    start, end = months_back(client, 3)
    sql = ("SELECT id, customer AS who, paid AS day, cents, CAST(julianday(paid)-julianday(issued) AS INTEGER) AS days "
           "FROM invoice WHERE client=? AND paid BETWEEN ? AND ? ORDER BY paid, id")
    rows = q(sql, client, start, end)
    total = sum(r["cents"] for r in rows)
    return Figure("dso", f"Days to get paid, receipts {start} to {end}", sum(r["days"] * r["cents"] for r in rows) / total, "days",
                  "Days from invoice to payment, weighted by amount.", sql, rows)


DEFINITIONS = [
    ("revenue", "Sales invoiced in a month"), ("spend", "Bank payments in a month"), ("spend:payroll", "Payroll paid in a month"),
    ("spend:suppliers", "Supplier payments in a month"), ("spend:rent", "Rent paid in a month"),
    ("spend:debt", "Loan payments in a month"), ("cash", "Cash balance"), ("overdue", "Invoices past due and unpaid"),
    ("concentration", "Share of sales from the largest customer"), ("dso", "Days customers take to pay"),
]


def compute(key: str, client: str, when: str = "last") -> Figure:
    start, end = last_full_month(client)
    if when == "prior":
        start, end = prior_month(start)
    if key == "revenue":
        return revenue(client, start, end)
    if key.startswith("spend"):
        return spend(client, start, end, key.partition(":")[2])
    if key == "cash":
        return cash(client, end if when == "prior" else "")
    return {"overdue": overdue, "concentration": concentration, "dso": dso}[key](client)
