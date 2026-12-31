"""Invented data: a clinical-stage drug company of about 300 people getting ready to sell its first product."""
from datetime import date

TODAY = date(2027, 1, 4)

# id, name, asked by, one-time cost $k, value per year $k, run cost per year $k, quarters, needed for launch, controlled, after
_ROWS = [
    ("sso", "Single sign-on and joiner / leaver", "IT and HR", 90, 240, 30, 1, True, "", []),
    ("erp", "ERP upgrade for product stock and revenue (NetSuite class)", "Finance", 520, 900, 140, 2, True, "SOX", ["sso"]),
    ("hris", "HR system replacement", "People team", 240, 330, 90, 2, True, "", ["sso"]),
    ("clm", "Contract lifecycle management", "Legal", 170, 360, 60, 2, True, "", ["sso"]),
    ("spend", "Travel and expense with cards (Concur class)", "Finance", 110, 260, 55, 1, True, "", ["hris"]),
    ("p2p", "Purchase requests and approvals", "Procurement", 150, 320, 45, 1, True, "SOX", ["erp"]),
    ("hcp", "Healthcare professional spend reporting", "Compliance", 160, 260, 40, 1, True, "GxP", ["spend"]),
    ("fpa", "Planning and budgeting tool", "Finance", 140, 280, 50, 2, False, "", ["erp"]),
    ("vendor", "Vendor master and risk checks", "Procurement", 80, 160, 20, 1, False, "", ["p2p"]),
    ("assist", "Assistant that answers policy questions", "All staff", 120, 110, 45, 1, False, "", ["sso"]),
]
_KEYS = ("id", "name", "by", "cost_k", "value_k", "run_k", "quarters", "launch", "control", "after")
REQUESTS = [dict(zip(_KEYS, r, strict=True)) for r in _ROWS]
BY_ID = {r["id"]: r for r in REQUESTS}

# system, vendor contract $k a year, seats bought, seats used, renews, notice days
CONTRACTS = [
    ("Accounting system", 96, 60, 34, date(2027, 6, 30), 90),
    ("HR system", 72, 350, 290, date(2027, 3, 31), 60),
    ("Expense tool", 38, 300, 180, date(2027, 2, 15), 60),
    ("Electronic signature", 54, 200, 75, date(2027, 9, 30), 30),
    ("Office and mail suite", 210, 420, 325, date(2027, 4, 30), 45),
    ("Project tracking", 45, 250, 90, date(2027, 7, 31), 60),
]
