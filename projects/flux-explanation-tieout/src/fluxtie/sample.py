"""One invented software company: operating expenses for October and November 2026."""
from .ledger import Line

THRESHOLD = 5_000_00
ALLOWED = 1_000_00
FEES, RENT, CLOUD, TRAVEL, MARKETING, PAY, SOFTWARE, INSURANCE = (
    "6100 Professional fees", "6200 Office rent", "6300 Cloud hosting", "6400 Travel", "6500 Marketing",
    "6600 Salaries", "6700 Software", "6800 Insurance")

_ROWS = [
    ("10-05", FEES, "Brightwater Legal", "BILL", "BW-771", "Monthly retainer", 10400),
    ("10-31", FEES, "Harlan Audit", "JOURNAL", "AUD-10", "Yearly audit, monthly share", 12000),
    ("10-28", FEES, "Tally Interim Staff", "BILL", "TI-88", "Interim controller", 18600),
    ("11-05", FEES, "Brightwater Legal", "BILL", "BW-802", "Monthly retainer", 10400),
    ("11-18", FEES, "Brightwater Legal", "BILL", "BW-815", "Office lease negotiation", 27800),
    ("11-30", FEES, "Harlan Audit", "JOURNAL", "AUD-11", "Yearly audit, monthly share", 12000),
    ("11-21", FEES, "Oakline Consulting", "BILL", "OC-14", "Billing system rollout, phase 1", 19500),
    ("11-12", FEES, "City Notary", "CARD", "", "Notary", 240),
    ("10-01", RENT, "Kestrel Property", "BILL", "R-1010", "Rent October", 30000),
    ("10-01", RENT, "Kestrel Property", "BILL", "P-1010", "Parking", 1200),
    ("11-02", RENT, "Kestrel Property", "BILL", "R-1011", "Rent November", 30000),
    ("11-02", RENT, "Kestrel Property", "BILL", "P-1011", "Parking", 1200),
    ("11-19", RENT, "Kestrel Property", "BILL", "R-1011", "Rent Nov, scanned copy", 30000),
    ("10-31", CLOUD, "Nimbus Cloud", "BILL", "NC-10", "Usage October", 84300),
    ("10-31", CLOUD, "Sparrow Delivery Network", "BILL", "SD-10", "Traffic October", 11000),
    ("11-30", CLOUD, "Nimbus Cloud", "BILL", "NC-11", "Usage November", 97900),
    ("10-17", TRAVEL, "Skyline Air", "CARD", "", "Flights", 6200),
    ("11-15", TRAVEL, "Skyline Air", "CARD", "", "Flights", 7100),
    ("11-20", TRAVEL, "Expo Halls", "BILL", "EH-2", "Trade show booth, second half", 9400),
    ("10-20", MARKETING, "Expo Halls", "BILL", "EH-1", "Trade show booth, first half", 9400),
    ("10-31", MARKETING, "Lumen Ads", "BILL", "LA-10", "Search ads October", 22000),
    ("11-30", MARKETING, "Lumen Ads", "BILL", "LA-11", "Search ads November", 22600),
    ("10-30", PAY, "Engineering", "PAYROLL", "PR-10", "Monthly salaries", 212000),
    ("10-30", PAY, "Sales", "PAYROLL", "PR-10", "Monthly salaries", 98000),
    ("10-30", PAY, "Support", "PAYROLL", "PR-10", "Monthly salaries", 41000),
    ("11-30", PAY, "Engineering", "PAYROLL", "PR-11", "Monthly salaries", 236500),
    ("11-30", PAY, "Sales", "PAYROLL", "PR-11", "Monthly salaries", 98000),
    ("11-30", PAY, "Support", "PAYROLL", "PR-11", "Monthly salaries", 41900),
    ("10-09", SOFTWARE, "Quill Office Suite", "BILL", "Q-10", "Licences", 18000),
    ("11-09", SOFTWARE, "Quill Office Suite", "BILL", "Q-11", "Licences", 18900),
    ("10-31", INSURANCE, "Anchor Mutual", "ACCRUAL", "POL-10", "Premium October, bill not in yet", 14000),
    ("11-08", INSURANCE, "Anchor Mutual", "BILL", "POL-10", "Premium October", 14000),
    ("11-30", INSURANCE, "Anchor Mutual", "ACCRUAL", "POL-11", "Premium November, bill not in yet", 14000),
]
LINES = [Line(f"L{i:03}", f"2026-{d}", a, p, s, r, m, amount * 100)
         for i, (d, a, p, s, r, m, amount) in enumerate(_ROWS, 101)]

LATE_BILL = Line("L190", "2026-11-30", FEES, "Brightwater Legal", "BILL", "BW-829", "Trademark filing", 8700_00)

# Written by hand to show the usual failure: the total ties, because the amount was made to fit.
FLUENT_DRAFT = {"drivers": [{
    "kind": "higher", "lines": ["L104", "L105"], "amount": "28940",
    "text": "Professional fees rose by $28,940 due to additional legal work on the funding round.", "quote": None}]}
