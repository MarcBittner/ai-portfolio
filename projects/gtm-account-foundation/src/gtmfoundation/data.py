"""Invented accounts and the five systems that each describe them their own way."""

import random
from datetime import date, timedelta

TODAY = date(2030, 3, 15)

NAMES = [
    "Alder Freight", "Basalt Health", "Cobalt Credit Union", "Driftwood Hotels", "Elm Street Insurance",
    "Foxglove Retail", "Granite Utilities", "Harbor Lending", "Indigo Airways", "Juniper Clinics",
    "Kestrel Logistics", "Larkspur Energy", "Meridian Telecom", "Nimbus Travel", "Orchard Bank",
    "Pinyon Software", "Quarry Manufacturing", "Redwood Pharmacy", "Saffron Foods", "Tamarack Schools",
    "Umber Home Services", "Verbena Media", "Willow Rentals", "Yarrow Benefits",
]
REGIONS = ["East", "Central", "West"]
INDUSTRIES = ["Financial services", "Healthcare", "Retail and travel", "Utilities and logistics"]
SEGMENTS = ["Enterprise", "Mid-market"]
PARTNERS = ["Direct", "Northline Partners", "Summit Resellers"]


def domain(name: str) -> str:
    return name.lower().replace(" ", "") + ".example"


def build() -> dict[str, list[tuple]]:
    r = random.Random(7)
    crm, intent, firmo, contacts, usage, finance = [], [], [], [], [], []
    for i, name in enumerate(NAMES):
        n = i + 1
        seats = r.choice([50, 100, 200, 400])
        arr = seats * r.choice([900, 1100, 1300])
        customer = i % 4 != 3
        crm.append((
            f"C{n:03d}", name if i % 5 else name + ", Inc.", domain(name), REGIONS[i % 3],
            SEGMENTS[0 if seats >= 200 else 1], PARTNERS[i % 3], "Customer" if customer else "Prospect",
            0 if customer else r.choice([60, 90, 140]) * 1000,
        ))
        # Vendors spell names their own way; two of them send no website at all.
        intent.append((f"I-{n}", name.upper(), "" if i in (5, 11) else "www." + domain(name), r.randint(10, 95)))
        firmo.append((f"F-{n}", name.replace(" ", "") if i == 8 else name, domain(name),
                      INDUSTRIES[i % 4], r.choice([300, 900, 2500, 8000])))
        for j, title in enumerate(("VP Operations", "Contact Center Director")):
            contacts.append((f"P-{n}-{j}", domain(name), f"{title}", f"lead{j}@{domain(name)}",
                             f"+1 555 01{n:02d} {1000 + n * 7 + j}"))
        if customer:
            adoption = r.choice([0.25, 0.45, 0.62, 0.78, 0.9])
            prior = max(1, int(seats * min(0.95, adoption * r.choice([0.8, 1.0, 1.35]))))
            now = int(seats * adoption)
            for week in range(8):
                active = prior if week < 4 else now
                usage.append((f"T-{n:03d}", domain(name), TODAY - timedelta(days=7 * (7 - week)), active,
                              active * r.randint(90, 130)))
            finance.append((f"B-{n}", f"C{n:03d}", seats, arr, TODAY + timedelta(days=r.randint(20, 330))))
    # Cases that cannot be joined safely.
    intent.append(("I-90", "Harbor Lending Group", "harborlendinggroup.example", 88))
    firmo.append(("F-90", "Meridian Telecom Services", "meridian-ts.example", "Utilities and logistics", 400))
    intent.append(("I-91", "Orchard", "", 71))
    return {"crm_accounts": crm, "intent_signals": intent, "firmographics": firmo, "contacts": contacts,
            "product_usage": usage, "subscriptions": finance}
