"""Invented ledgers for a three-entity group."""

from datetime import date
from decimal import Decimal

ENTITIES = {"US": ("Harbor US", "USD"), "UK": ("Harbor UK", "GBP"), "DE": ("Harbor DE", "EUR")}
MONTHS = ["2026-09", "2026-10", "2026-11"]
CLOSED = MONTHS[:2]
RATES = {"USD": ["1", "1", "1"], "GBP": ["1.3142", "1.3311", "1.2987"], "EUR": ["1.0874", "1.0932", "1.0655"]}
INCOME = ["Product revenue", "Services revenue"]
COST_OF_SALES = ["Cost of services"]
OVERHEADS = ["Payroll", "Marketing", "Software"]
INTERCOMPANY_IN, INTERCOMPANY_OUT = "Intercompany fee income", "Intercompany fee expense"

_BASE = {
    "US": {"Product revenue": 184000, "Services revenue": 52000, "Cost of services": 41000,
           "Payroll": 96000, "Marketing": 22000, "Software": 11800},
    "UK": {"Product revenue": 61000, "Services revenue": 24000, "Cost of services": 17500,
           "Payroll": 38000, "Marketing": 7400, "Software": 4100},
    "DE": {"Product revenue": 47000, "Services revenue": 18500, "Cost of services": 12800,
           "Payroll": 31000, "Marketing": 5200, "Software": 3300},
}
_MEMOS = {
    "Product revenue": ["Annual licences", "Monthly subscriptions", "Seat upgrades"],
    "Services revenue": ["Onboarding project", "Advisory retainer"],
    "Cost of services": ["Hosting", "Contractors"],
    "Payroll": ["Salaries", "Employer taxes"],
    "Marketing": ["Paid search", "Trade show"],
    "Software": ["Accounting system", "Team tools"],
}
# share of the month per line, in hundredths
_SPLIT = {2: [63, 37], 3: [52, 31, 17]}


def transactions() -> list[tuple]:
    rows, n = [], 1000
    for m, month in enumerate(MONTHS):
        year, mon = map(int, month.split("-"))
        for entity, (_, currency) in ENTITIES.items():
            for account, base in _BASE[entity].items():
                memos = _MEMOS[account]
                for i, memo in enumerate(memos):
                    n += 1
                    cents = base * _SPLIT[len(memos)][i] * (100 + 3 * m) // 100 + (n * 37) % 97
                    rows.append((f"{entity}-{n}", entity, date(year, mon, 3 + 9 * i), account, memo,
                                 Decimal(cents) / 100, currency))
        for entity, fee in (("UK", 9000), ("DE", 6500)):
            n += 2
            day = date(year, mon, 28)
            rows.append((f"US-{n}", "US", day, INTERCOMPANY_IN, f"Platform fee to {ENTITIES[entity][0]}",
                         Decimal(fee), "USD"))
            rows.append((f"{entity}-{n + 1}", entity, day, INTERCOMPANY_OUT, "Platform fee from Harbor US",
                         Decimal(fee), "USD"))
    return rows


def pending_changes(rows: list[tuple]) -> list[tuple]:
    """What the accounting system sends next: (kind, id, date, entity, account, memo, amount, currency)."""

    def pick(entity, account, memo):
        return next(r for r in rows if r[1] == entity and r[3] == account and r[4] == memo
                    and r[2].month == 11)

    moved = pick("DE", "Software", "Team tools")
    voided = pick("US", "Product revenue", "Seat upgrades")
    amended = pick("UK", "Cost of services", "Contractors")
    nov = date(2026, 11, 29)
    changes = [
        ("new", "UK-9001", nov, "UK", "Services revenue", "Late timesheet billing", Decimal("4200.00"), "GBP"),
        ("new", "DE-9002", nov, "DE", "Payroll", "Holiday accrual", Decimal("2750.00"), "EUR"),
        ("amended", amended[0], amended[2], "UK", amended[3], amended[4], amended[5] + Decimal("615.40"), "GBP"),
        ("recoded", moved[0], moved[2], "DE", "Marketing", moved[4], moved[5], "EUR"),
        ("deleted", voided[0], voided[2], "US", voided[3], voided[4], voided[5], "USD"),
    ]
    return changes
