"""Invented members of six invented health plans, the same on every start."""

from __future__ import annotations

from datetime import date, timedelta
from random import Random

# plan: name, guaranteed use in percent, members, share who changed tier in March, share who never use the card
PLANS = {
    "ALD": ("Alder Advantage", 38.0, 520, 0.05, 0.24),
    "BRK": ("Brookline Senior Care", 47.0, 430, 0.21, 0.27),
    "CDR": ("Cedar Valley Health", 35.0, 610, 0.03, 0.31),
    "DUN": ("Dunmore Dual Complete", 45.0, 340, 0.17, 0.20),
    "ELM": ("Elmwood Community", 33.0, 470, 0.08, 0.36),
    "FOX": ("Foxglove Medicare", 35.0, 290, 0.02, 0.26),
}
MONTHS = [date(2026, 2, 1), date(2026, 3, 1), date(2026, 4, 1)]
WALLETS = {"grocery": 75, "otc": 50, "transport": 40}


def build() -> dict[str, list[tuple]]:
    rng = Random(310326)
    out: dict[str, list[tuple]] = {"plans": [], "coverage": [], "allowances": [], "card_purchases": []}
    member = purchase = 0
    for plan, (name, guarantee, size, changed, idle) in PLANS.items():
        out["plans"].append((plan, name, guarantee))
        for _ in range(size):
            member += 1
            switched = rng.random() < changed
            left = not switched and rng.random() < 0.03
            if switched:
                day = date(2026, 3, rng.randint(9, 22))
                out["coverage"] += [(member, plan, "basic", date(2026, 1, 1), day - timedelta(days=1)),
                                    (member, plan, "plus", day, date(2026, 12, 31))]
            else:
                end = date(2026, 3, rng.randint(5, 28)) if left else date(2026, 12, 31)
                out["coverage"].append((member, plan, rng.choice(["basic", "plus"]), date(2026, 1, 1), end))
            # People who move up a tier are the ones who use the card most.
            appetite = 0.0 if not switched and rng.random() < idle else rng.uniform(0.75, 1.0) if switched else rng.uniform(0.45, 1.0)
            for month in MONTHS:
                if left and month > date(2026, 3, 1):
                    continue
                for wallet, funded in WALLETS.items():
                    out["allowances"].append((member, month, wallet, funded))
                    share = appetite * (0.35 if wallet == "transport" else 1.0)
                    rest = round(funded * share, 2)
                    while rest > 4:
                        purchase += 1
                        amount = min(rest, round(rng.uniform(6, 34), 2))
                        rest = round(rest - amount, 2)
                        day = month + timedelta(days=rng.randint(0, 27 if month.month == 2 else 29))
                        posted = day + timedelta(days=rng.choice([0, 1, 1, 2, 3]))
                        status = rng.choices(["SETTLED", "PENDING", "REVERSED"], [86, 8, 6])[0]
                        out["card_purchases"].append((purchase, member, wallet, day, posted, amount, status))
    return out
