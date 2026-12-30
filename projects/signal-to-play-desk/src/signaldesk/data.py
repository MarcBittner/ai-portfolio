"""Invented seller (Fernbrook, shift-scheduling software) and invented accounts."""

TODAY = "2026-03-20"

ACCOUNTS = {
    "harbor": {"name": "Harbor Foods", "domain": "harborfoods.example", "stage": "customer", "seats": 40, "opted_out": False, "open_ticket": False},
    "juniper": {"name": "Juniper Clinics", "domain": "juniperclinics.example", "stage": "customer", "seats": 25, "opted_out": False, "open_ticket": True},
    "cobalt": {"name": "Cobalt Logistics", "domain": "cobaltlogistics.example", "stage": "prospect", "seats": 0, "opted_out": False, "open_ticket": False},
    "sable": {"name": "Sable Hotels", "domain": "sablehotels.example", "stage": "prospect", "seats": 0, "opted_out": False, "open_ticket": False},
    "orchard": {"name": "Orchard Retail", "domain": "orchardretail.example", "stage": "prospect", "seats": 0, "opted_out": True, "open_ticket": False},
    "quarry": {"name": "Quarry Fitness", "domain": "quarryfitness.example", "stage": "trial", "seats": 8, "opted_out": False, "open_ticket": False},
}

# kind decides the weight group; public=False means the buyer never told us this, so a message may not repeat it
SIGNALS = [
    ("s01", "product", "Harbor Foods", "harborfoods.example", "2026-03-17", "seat_limit", "Harbor Foods is using 39 of 40 seats", True),
    ("s02", "product", "harbor-foods", "harborfoods.example", "2026-03-12", "usage_up", "Schedules published rose from 110 to 180 a week", True),
    ("s03", "crm", "Harbor Foods Inc.", "", "2026-03-04", "meeting", "Operations lead asked about a second warehouse", True),
    ("s04", "product", "Juniper Clinics", "juniperclinics.example", "2026-03-18", "seat_limit", "Juniper Clinics is using 25 of 25 seats", True),
    ("s05", "crm", "Juniper Clinics", "juniperclinics.example", "2026-03-19", "ticket", "Open ticket: exported rotas show the wrong times", True),
    ("s06", "web", "cobaltlogistics.example", "cobaltlogistics.example", "2026-03-19", "pricing_visit", "Someone on the company network read the pricing page 4 times", False),
    ("s07", "market", "Cobalt Logistics", "", "2026-03-10", "hiring", "Posted 12 openings for warehouse shift leads", True),
    ("s08", "crm", "Cobalt Logistics", "cobaltlogistics.example", "2026-02-20", "meeting", "Met at a trade show; wants to stop scheduling in spreadsheets", True),
    ("s09", "market", "Sable Hotels", "sablehotels.example", "2026-03-15", "hiring", "Announced 3 new hotels opening this summer", True),
    ("s10", "web", "Sable Hotels Group", "sablehg.example", "2026-03-18", "pricing_visit", "Someone on the company network read the pricing page 6 times", False),
    ("s11", "market", "Orchard Retail", "orchardretail.example", "2026-03-16", "hiring", "Posted 30 openings for store staff", True),
    ("s12", "crm", "Orchard Retail", "orchardretail.example", "2026-01-28", "opt_out", "Asked us not to email them again", True),
    ("s13", "product", "Quarry Fitness", "quarryfitness.example", "2026-03-19", "usage_up", "Trial: 6 of 8 invited staff signed in this week", True),
    ("s14", "product", "Quarry Fitness", "quarryfitness.example", "2026-02-02", "trial_start", "Started a trial with 8 seats", True),
]

FIELDS = ("id", "source", "seen_as", "domain", "date", "kind", "text", "public")
RECORDS = [dict(zip(FIELDS, s, strict=True)) for s in SIGNALS]
