"""A made-up office building, December 2026. All money is integer cents."""
MONTH_START = "2026-12-01"
MONTH_DAYS = 31
RENT_ACCOUNT = "4000"
OTHER_ACCOUNT = "4900"
ACCOUNTS = {RENT_ACCOUNT: "Base rent", OTHER_ACCOUNT: "Other income"}

_ROWS = [
    ("100", "coffee shop", 6200), ("110", "pharmacy", 8900), ("120", "bank branch", 11400),
    ("200", "law office", 14750), ("210", "dental practice", 7300), ("220", "travel agent", 3850),
    ("230", "tutoring centre", 4100), ("300", "engineering firm", 18600), ("310", "insurance broker", 5250),
    ("320", "design studio", 4700), ("330", "software company", 12800), ("340", "recruiter", 3600),
    ("400", "accounting firm", 13900), ("410", "medical billing office", 6450), ("420", "marketing agency", 7850),
    ("430", "architect", 8200), ("500", "consulting firm", 15300), ("510", "title company", 5900),
    ("520", "nonprofit", 3200), ("530", "surveyor", 2950), ("600", "wealth adviser", 9600),
    ("610", "physiotherapist", 4450), ("620", "publisher", 5100), ("630", "staffing agency", 4800),
]

LEASES = [{"suite": s, "tenant": t, "rent": d * 100, "start": "2023-01-01", "end": "2029-12-31",
           "free_month": None, "clause": "Monthly base rent, billed on the 1st."} for s, t, d in _ROWS]
_BY = {x["suite"]: x for x in LEASES}
_BY["330"].update(start="2025-12-01", end="2030-11-30", free_month="2026-12",
                  clause="Lease amendment 1: base rent is waived for December 2026.")
_BY["420"].update(start="2026-12-16", end="2031-12-31",
                  clause="Lease starts December 16, 2026. A part month is billed by the day.")
_BY["510"].update(start="2021-12-01", end="2026-11-30",
                  clause="Lease ended November 30, 2026. Keys returned; no renewal signed.")


def rent_roll():
    """The property system's export: suite -> scheduled monthly rent."""
    return {x["suite"]: (0 if x["end"] < MONTH_START else x["rent"]) for x in LEASES}


def _line(n, suite, account, amount, memo):
    return {"entry": f"JE-{n:03d}", "suite": suite, "account": account, "amount": amount, "memo": memo}


def ledger():
    """December postings in the accounting books."""
    out = []
    for x in LEASES:
        s, amount, account = x["suite"], x["rent"], RENT_ACCOUNT
        if s == "330":
            continue
        if s == "420":
            amount = amount * 16 // MONTH_DAYS
        if s == "210":
            account = OTHER_ACCOUNT
        out.append(_line(len(out) + 1, s, account, amount, "December rent"))
    out.append(_line(len(out) + 1, "120", OTHER_ACCOUNT, 45000, "December parking"))
    out.append(_line(len(out) + 1, "400", OTHER_ACCOUNT, 12500, "After-hours air conditioning"))
    return out
