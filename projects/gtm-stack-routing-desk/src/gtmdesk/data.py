"""Invented tool stack and inbound leads. Seeded, so every visitor sees the same quarter."""
import random

# name, job, annual cost, seats, seats used in 30 days, owner, path into the CRM, days to renewal
TOOLS = [
    ("CRM (Salesforce)", "System of record", 96000, 40, 38, "Sales ops", "System of record", 210),
    ("Marketing automation", "Email and nurture", 42000, 8, 7, "Marketing ops", "Native sync", 75),
    ("Outbound sequencer", "Sales sequences", 28800, 20, 17, "Sales ops", "Native sync", 140),
    ("Partner-team sequencer", "Sales sequences", 9600, 8, 3, "Partnerships", "CSV upload by hand", 40),
    ("Call recorder", "Call recording", 31200, 22, 19, "Sales ops", "Native sync", 190),
    ("Meeting note taker", "Call recording", 6000, 25, 6, "", "No connection", 55),
    ("Contact enrichment", "Contact data", 24000, 12, 10, "Marketing ops", "Native sync", 260),
    ("Second enrichment vendor", "Contact data", 18000, 10, 2, "", "CSV upload by hand", 30),
    ("Account intent data", "Buying signals", 36000, 15, 3, "Marketing ops", "Native sync", 85),
    ("Webinar platform", "Events", 8400, 4, 3, "Field marketing", "CSV upload by hand", 120),
    ("Event badge scanner", "Event capture", 3600, 6, 5, "Field marketing", "CSV upload by hand", 300),
    ("Form and scheduler", "Meeting booking", 7200, 20, 16, "Marketing ops", "Native sync", 95),
    ("Attribution dashboard", "Attribution", 22000, 6, 1, "", "Native sync", 65),
    ("Sales enablement library", "Sales content", 14400, 30, 8, "Marketing", "No connection", 170),
]

REGIONS = ("East", "Central", "West")
SOURCES = ("Demo request", "Event", "Partner referral", "Content download", "Paid search")


def leads(n: int = 90) -> list[dict]:
    rnd = random.Random(20260301)
    out = []
    for i in range(1, n + 1):
        source = rnd.choices(SOURCES, weights=(3, 2, 1, 3, 2))[0]
        tier = rnd.choices((1, 2, 3), weights=(2, 3, 5))[0]
        out.append({
            "id": f"L-{1000 + i}", "tier": tier, "source": source, "region": rnd.choice(REGIONS),
            "score": min(99, rnd.randint(20, 85) + (20 if source == "Demo request" else 0)),
            # Hours the buyer waits before the conversation goes cold.
            "patience": rnd.choice((2, 4, 8, 24, 24, 48, 96)),
            "value": {1: 60000, 2: 28000, 3: 9000}[tier],
            "lag": round(rnd.uniform(0.5, 1.8), 2),
            "rep": rnd.randint(1, 3),
        })
    return out
