"""Invented records for a company that rents and supports wearable heart monitors."""

import random

MONTHS = ["2026-09", "2026-10", "2026-11"]

# id, source system, name, tax id, postcode
ACCOUNTS = [
    ("CRM-101", "CRM", "Cedar Ridge Cardiology", "41-7702219", "98011"),
    ("ERP-552", "ERP", "Cedar Ridge Cardiology PLLC", "41-7702219", "98011"),
    ("CRM-102", "CRM", "Harbor View Heart Center", "36-1180457", "98104"),
    ("BIL-907", "Billing", "Harborview Heart Ctr", "36-1180457", "98104"),
    ("CRM-103", "CRM", "Lakeside Electrophysiology", "77-4019823", "98033"),
    ("ERP-560", "ERP", "Summit Valley Medical Group", "52-6630148", "99201"),
    ("BIL-911", "Billing", "Summit Valley Medical Partners", "58-2204716", "99201"),
    ("CRM-104", "CRM", "North Fork Regional Hospital", "23-9051376", "98501"),
]

# The old warehouse maps these by hand inside its load script.
OLD_ALIASES = {"ERP-552": "CRM-101", "BIL-907": "CRM-102"}

REGION = {"98011": "Puget Sound", "98104": "Puget Sound", "98033": "Puget Sound",
          "99201": "Eastern", "98501": "South Sound"}

# id, report, what it counts, semantic model that replaces it
REPORTS = [
    ("rentals", "Monitor rentals by clinic", "rentals", "Clinic activity"),
    ("revenue", "Billed revenue by region", "revenue", "Revenue"),
    ("wear", "Patient wear hours by month", "wear", "Therapy adherence"),
]

DOMAINS = [
    # domain, owner who sets the threshold, steward who works the queue, threshold %
    ("Clinic account", "VP Sales Operations", "CRM administrator", 100),
    ("Wear reading", "Director of Clinical Operations", "Patient services lead", 100),
    ("Rental order", "Director of Supply Chain", "Order desk lead", 95),
]

FIELDS = {"Clinic name": "General", "Region": "General", "Rental count": "Confidential",
          "Billed amount": "Financial", "Patient name": "PHI", "Date of birth": "PHI",
          "Wear hours": "PHI"}

LABELS = ["General", "Confidential", "Financial", "PHI"]

SUBMISSION = {
    "title": "Low-wear patients by clinic",
    "author": "Analyst in Clinical Operations",
    "model": "Spreadsheet export",
    "fields": ["Clinic name", "Patient name", "Wear hours"],
    "label": "General",
    "row_level_security": False,
    "shared_outside": True,
    "owner": "",
}


def rows():
    rng = random.Random(7)
    rentals, invoices, wear = [], [], []
    for month in MONTHS:
        for account, *_ in ACCOUNTS:
            for i in range(rng.randint(4, 9)):
                order = f"R-{month[5:]}-{account}-{i}"
                device = "" if order in ("R-10-CRM-104-1",) else f"WCD-{rng.randint(1000, 9999)}"
                rentals.append((order, account, month, device))
                invoices.append((f"INV-{order}", account, month, rng.choice([2850, 3100, 3400])))
    for month in MONTHS:
        for patient in range(1, 41):
            wear.append((f"P-{patient:03d}", month, round(rng.uniform(380, 690), 1)))
    return rentals, invoices, wear
