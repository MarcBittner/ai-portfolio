"""Invented decision points of an invented freight and grocery distributor."""

FIELDS = ("id", "decision", "owner", "per_year", "bad_rate", "cost_bad", "cost_act", "saved",
          "months", "labels", "access_days", "lead_days")

ROWS = [
    ("late", "Which shipments will miss the delivery window", "Head of dispatch",
     180000, 0.08, 140, 12, 0.55, 30, "ready", 10, 2),
    ("spoil", "Which fresh pallets will spoil before they sell", "Depot manager",
     60000, 0.11, 620, 35, 0.45, 26, "ready", 21, 5),
    ("churn", "Which accounts will move to another carrier", "Commercial director",
     2400, 0.09, 18000, 900, 0.30, 36, "partial", 14, 60),
    ("hold", "Which containers will be held at customs", "Trade compliance lead",
     9000, 0.06, 2100, 160, 0.40, 14, "partial", 45, 7),
    ("claim", "Which damage claims to inspect before paying", "Claims supervisor",
     14000, 0.07, 1300, 85, 0.60, 48, "ready", 30, 3),
    ("breakdown", "Which trucks will break down on route", "Fleet manager",
     52000, 0.02, 3400, 190, 0.50, 7, "none", 90, 10),
]

CASES = {r[0]: dict(zip(FIELDS, r, strict=True)) for r in ROWS}

BRIEFS = {
    "late": {
        "question": "Which shipments should dispatch upgrade or reroute today?",
        "target": "Shipment arrives after its promised window, predicted within 2 days of pickup",
        "sources": "Orders, scan events, lane history, weather forecast issued before pickup",
        "baseline": "Dispatch flags the lanes that were late last month",
        "kpi": "Late shipments per 1,000 down 15 by week 12",
        "owner": "Head of dispatch",
    },
    "spoil": {
        "question": "Which pallets should the depot discount or move first?",
        "target": "Pallet written off, predicted within 5 days of arrival",
        "sources": "Receiving log, temperature readings, sales by store, shelf-life table",
        "baseline": "Oldest pallet ships first",
        "kpi": "Write-offs down 10 percent by week 16",
        "owner": "Depot manager",
    },
}
