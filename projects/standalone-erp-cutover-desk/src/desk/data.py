"""Invented company with a US and a Canadian entity, splitting from its former parent."""

from typing import NamedTuple

CAD_RATE = 0.72


class Line(NamedTuple):
    id: str
    account: str
    currency: str
    amount: float  # debit positive, credit negative
    party: str


ACCOUNTS = {
    "1000": "Cash",
    "1200": "Trade receivables",
    "1250": "Unbilled field work",
    "1500": "Vehicles and equipment",
    "2000": "Trade payables",
    "2300": "Accrued payroll",
    "2650": "Owed to former parent",
    "3000": "Equity",
}
# old account -> new account. 1450 is deliberately missing: it is one of the defects.
MAPPING = {"1000": "1000", "1010": "1000", "1200": "1200", "1500": "1500", "2000": "2000",
           "2300": "2300", "2600": "2000", "3000": "3000"}

_ROWS = [
    ("GL-1000", "1000", "USD", 412300.00, "US operating bank"),
    ("GL-1010", "1010", "CAD", 186500.00, "Canada operating bank"),
    ("AR-7781", "1200", "USD", 128400.00, "Ridgeline Water District"),
    ("AR-7790", "1200", "USD", 64250.00, "Cobalt Foods"),
    ("AR-7802", "1200", "USD", 91875.00, "Prairie Solar Partners"),
    ("AR-C114", "1200", "CAD", 77300.00, "Kestrel Wind Farm"),
    ("WIP-031", "1450", "USD", 96400.00, "Work done, not yet billed"),
    ("FA-200", "1500", "USD", 735000.00, "Fleet and test equipment"),
    ("AP-5102", "2000", "USD", -38720.00, "Summit Electrical Supply"),
    ("AP-5117", "2000", "USD", -21460.00, "Lakeside Cable"),
    ("AP-5140", "2000", "USD", -12985.00, "Orchard Fleet Leasing"),
    ("AP-C023", "2000", "CAD", -26800.00, "Birchmount Rentals"),
    ("GL-2300", "2300", "USD", -88700.00, "Pay earned, not yet paid"),
    ("IC-0009", "2600", "USD", -148000.00, "Former parent: shared services"),
]
LINES = [Line(*r) for r in _ROWS]
DUPLICATE_OF = "AP-5117"  # the same invoice under a second vendor record, "Lakeside Cable Ltd."


def _equity() -> Line:
    total = sum(r.amount * (CAD_RATE if r.currency == "CAD" else 1) for r in LINES)
    return Line("GL-3000", "3000", "USD", round(-total, 2), "Opening equity")


LINES.append(_equity())

FIXES = {
    "map": ("Map old account 1450 to unbilled field work", "Account 1450 has no new account, so its balance is not loaded."),
    "rate": (f"Set the Canadian dollar rate to {CAD_RATE}", "Canadian lines load at 1 to 1 because the currency has no rate."),
    "vendor": ("Merge the two Lakeside vendor records", "Invoice AP-5117 is in the export under both records and loads twice."),
    "sign": ("Load accrued payroll as a credit", "The load template reads account 2300 as a debit."),
    "parent": ("Map what is owed to the former parent to its own account", "Account 2600 lands in trade payables and would be paid as a vendor bill."),
}

ADMINS = [
    ("j.hollis", "NetSuite administrator", "Former parent"),
    ("svc-parent-sync", "Integration role with write access", "Former parent"),
    ("r.okonkwo", "Bank file approver", "Former parent"),
]

# id, name, owner, hours, waits for
TASKS = [
    ("freeze", "Freeze the old books", "Finance", 2, []),
    ("export", "Export balances and open items", "IT", 6, ["freeze"]),
    ("identity", "Move sign-in to the company's own tenant", "IT", 10, ["freeze"]),
    ("bank", "New bank accounts live, payment file tested", "Finance", 8, ["export"]),
    ("load", "Load balances and open items into NetSuite", "IT", 14, ["export"]),
    ("tie", "Tie out and sign off", "Controller", 9, ["load"]),
    ("fsm", "Reconnect field work orders to billing", "IT", 10, ["load", "identity"]),
    ("hr", "Point payroll and HR at the new employer", "HR", 12, ["identity"]),
    ("occ", "Send control centre alerts to the new ticket queue", "Operations", 6, ["identity"]),
    ("restore", "Restore a backup of the new system", "IT", 8, ["load"]),
    ("smoke", "Run one job from work order to invoice", "Operations", 5, ["fsm", "tie"]),
    ("open", "Open to users", "IT director", 2, ["smoke", "bank", "hr", "occ", "restore"]),
]
WINDOW_HOURS = 60  # Friday 18:00 to Monday 06:00
SPARE_HOURS = 4
ROLLBACK_HOUR = 42  # Sunday 12:00: without a signed tie-out by now, go back to the old books

# day after go-live, step, owner, fixes it depends on
CLOSE = [
    (1, "Reconcile both banks", "Finance", ["rate"]),
    (2, "Age receivables and bill the finished field work", "Finance", ["map", "rate"]),
    (2, "Post payables and accruals", "Finance", ["vendor", "rate"]),
    (3, "Check the payroll accrual against the register", "HR", ["sign"]),
    (4, "Send the former parent its statement", "Controller", ["parent"]),
    (5, "Review and lock the first period", "Controller", ["map", "rate", "vendor", "sign", "parent"]),
]
