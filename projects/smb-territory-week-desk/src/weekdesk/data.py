"""A made-up territory. Every company, figure and price here is invented."""

from __future__ import annotations

import random
from functools import lru_cache

PRODUCTS = {"Email": 36, "Endpoint": 42, "Mobile": 24, "Browser": 18}  # list price per seat per year, invented
QUARTER = {"quota": 120_000, "closed": 41_000, "days_left": 75}
STAGES = ["Prospect", "Qualified", "Discovery done", "Proposal", "Negotiation"]
PARTNERS = ["Copperline IT", "Bluefin Managed Services", "Ridgeway Resellers", "Tallgrass Networks"]
SIGNALS = ["phishing incident last month", "current vendor renews soon", "added seats this quarter", "staff moved to remote work",
           "moved key work into web apps", ""]
_FIRST = ["Alder", "Basalt", "Cedar", "Dunmore", "Elkhorn", "Fairlake", "Garnet", "Harbor", "Ironwood", "Juniper", "Kestrel", "Larkspur",
          "Marlow", "Northgate", "Orchard", "Pinecrest", "Quarry", "Redfern", "Stonebridge", "Thornbury"]
_SECOND = [("Dental Group", "Healthcare"), ("Logistics", "Transport"), ("Legal", "Legal"), ("Accounting", "Finance"),
           ("Builders", "Construction"), ("Foods", "Manufacturing"), ("Academy", "Education")]


@lru_cache(maxsize=4)
def accounts(seed: int = 7) -> tuple[dict, ...]:
    r = random.Random(seed)
    names = [(f"{a} {b}", ind) for a in _FIRST for b, ind in _SECOND]
    r.shuffle(names)
    out = []
    for i, (name, industry) in enumerate(names[:120]):
        seats = r.choice([12, 18, 25, 40, 60, 85, 120, 180, 260, 400])
        stage = r.choices(STAGES, [40, 22, 16, 12, 10])[0]
        owned = r.sample(list(PRODUCTS), r.choice([0, 0, 0, 1, 1, 2]))
        signal = r.choice(SIGNALS)
        free = [p for p in PRODUCTS if p not in owned]
        lead = best_product(signal, free)
        open_deal = stage != "Prospect"
        out.append({
            "id": f"a{i:03d}", "account": name, "industry": industry, "seats": seats,
            "mail": r.choice(["Microsoft 365", "Google Workspace"]), "owned": owned, "signal": signal,
            "partner": r.choice(PARTNERS) if r.random() < 0.4 else "", "stage": stage,
            "amount": round(seats * PRODUCTS[lead] * r.uniform(0.8, 1.15), -1) if open_deal else 0,
            "last_touch_days": r.randint(1, 40),
            "next_step": r.choice(["Demo booked", "Quote sent", "Call back", "Trial running"] * 2 + [""]),
            "close_in_days": r.randint(-8, 110) if open_deal else None,
        })
    return tuple(out)


FIT = {"phishing incident last month": "Email", "current vendor renews soon": "Endpoint", "added seats this quarter": "Endpoint",
       "staff moved to remote work": "Mobile", "moved key work into web apps": "Browser"}


def best_product(signal: str, free: list[str]) -> str:
    wanted = FIT.get(signal, "Email")
    return wanted if wanted in free else (free[0] if free else "Email")
