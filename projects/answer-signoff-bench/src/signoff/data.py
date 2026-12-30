"""Made-up records for a made-up company, in two sources that do not share a definition of anything."""

REGIONS = ["West", "East", "North", "South"]
OWNERS = ["R. Okafor", "L. Brandt", "S. Imai"]
MONTHS = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]

# id, name, region, segment field in the CRM, seats, CRM status
_ACCOUNTS = [
    ("A01", "Alder Freight", "West", "Enterprise", 900, "active"),
    ("A02", "Birch Clinics", "West", "Mid-market", 620, "active"),
    ("A03", "Cedar Foods", "West", "Mid-market", 140, "active"),
    ("A04", "Dogwood Labs", "West", "Enterprise", 210, "active"),
    ("A05", "Elm Utilities", "East", "Enterprise", 1500, "active"),
    ("A06", "Fir Insurance", "East", "Mid-market", 510, "churned"),
    ("A07", "Gum Retail", "East", "Small", 45, "active"),
    ("A08", "Hazel Schools", "North", "Small", 80, "active"),
    ("A09", "Ironwood Mining", "North", "Enterprise", 700, "active"),
    ("A10", "Juniper Travel", "North", "Mid-market", 260, "active"),
    ("A11", "Kauri Media", "South", "Small", 30, "active"),
    ("A12", "Larch Motors", "South", "Mid-market", 530, "active"),
]

ACCOUNTS = [
    dict(id=i, name=n, region=r, segment=s, seats=q, status=t, owner=OWNERS[k % 3])
    for k, (i, n, r, s, q, t) in enumerate(_ACCOUNTS)
]

# account, monthly amount, first and last month index billed
_BILLING = [
    ("A01", 12000, 0, 5), ("A02", 8000, 0, 5), ("A03", 2000, 0, 5), ("A04", 3000, 0, 2),
    ("A05", 20000, 0, 5), ("A06", 6000, 0, 4), ("A07", 500, 0, 1), ("A08", 900, 0, 5),
    ("A09", 9000, 0, 5), ("A10", 4000, 0, 2), ("A11", 400, 2, 5), ("A12", 7000, 0, 5),
]
_REFUNDS = {("A01", 3): 4000, ("A05", 4): 20000, ("A09", 4): 3000, ("A12", 5): 1000}

INVOICES = [
    dict(id=f"INV-{a}-{MONTHS[m][5:]}", account=a, month=MONTHS[m], amount=v, refunded=_REFUNDS.get((a, m), 0))
    for a, v, lo, hi in _BILLING
    for m in range(lo, hi + 1)
]

# id, account, month, priority
_TICKETS = [
    ("T01", "A01", "2026-12", "urgent"), ("T02", "A01", "2026-12", "normal"), ("T03", "A02", "2026-11", "urgent"),
    ("T04", "A05", "2026-12", "urgent"), ("T05", "A05", "2026-12", "urgent"), ("T06", "A06", "2026-10", "normal"),
    ("T07", "A09", "2026-12", "normal"), ("T08", "A10", "2026-09", "normal"), ("T09", "A12", "2026-12", "urgent"),
    ("T10", "A03", "2026-12", "normal"),
]
TICKETS = [dict(id=i, account=a, month=m, priority=p) for i, a, m, p in _TICKETS]
