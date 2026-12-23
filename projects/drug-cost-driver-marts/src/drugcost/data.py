"""Invented claims and an invented third-party drug price file, deterministic."""

import random
from datetime import date, timedelta

# name, class, equivalence group, brand/generic, list price per unit, units per day
DRUGS = [
    ("Arvelix pen", "Immunology", "arvelimab", "brand", 1690.0, 0.0714),
    ("Arvelimab-adbx pen", "Immunology", "arvelimab", "biosimilar", 930.0, 0.0714),
    ("Dostrel 10 mg", "Diabetes", "dostrel", "brand", 19.4, 1),
    ("Glycara 5 mg", "Diabetes", "glycara", "brand", 17.8, 1),
    ("Metformin 500 mg", "Diabetes", "metformin", "generic", 0.11, 2),
    ("Zintiva 1 mg pen", "Weight and diabetes", "zintiva", "brand", 242.0, 0.1429),
    ("Lipravan 20 mg", "Cardiac", "lipravan", "brand", 9.8, 1),
    ("Lipravan generic 20 mg", "Cardiac", "lipravan", "generic", 0.42, 1),
    ("Nerovan 100 mcg", "Respiratory", "nerovan", "brand", 2.9, 4),
    ("Nerovan generic 100 mcg", "Respiratory", "nerovan", "generic", 1.1, 4),
    ("Sertraline 50 mg", "Behavioral health", "sertraline", "generic", 0.14, 1),
    ("Lisinopril 10 mg", "Cardiac", "lisinopril", "generic", 0.09, 1),
]
# Share of claims per drug in each quarter: the mix shift the marts should surface.
WEIGHTS = {
    "Q2": [30, 6, 60, 50, 150, 24, 55, 70, 40, 45, 110, 120],
    "Q3": [31, 8, 58, 50, 150, 52, 52, 78, 38, 48, 112, 120],
}
PRICE_RISE = {"Arvelix pen": 1.06, "Dostrel 10 mg": 1.045, "Zintiva 1 mg pen": 1.03, "Lipravan 20 mg": 1.02}
FIRST = ["Ana", "Ben", "Carla", "Dev", "Elena", "Femi", "Grace", "Hugo", "Ines", "Jonah", "Kira", "Luis"]
LAST = ["Abbott", "Barros", "Chen", "Dietz", "Ekwueme", "Farah", "Grant", "Haddad", "Ito", "Jansen", "Kaur"]
PLANS = ["Harbor Freight Co-op", "Lakeside Schools", "Summit Builders"]


def ndc11(i: int) -> str:
    return f"{70000 + i:05d}{100 + i:04d}{1:02d}"


def ndc_hyphen(i: int) -> str:
    """The vendor's 10-digit 5-3-2 form, which does not join to the 11-digit NDC on claims."""
    return f"{70000 + i:05d}-{100 + i:03d}-01"


def drug_file() -> list[dict]:
    rows = []
    for i, (name, klass, group, kind, price, _) in enumerate(DRUGS):
        for eff, p in (("2026-04-01", price), ("2026-07-01", round(price * PRICE_RISE.get(name, 1.0), 4))):
            raw_ndc = ndc_hyphen(i) if i % 3 == 0 else ndc11(i)
            rows.append(
                {
                    "ndc": raw_ndc,
                    "drug_name": name,
                    "therapeutic_class": klass,
                    "equivalence_group": group,
                    "brand_generic": kind,
                    "unit_price": p,
                    "effective_date": eff,
                }
            )
    rows.append(dict(rows[4]))
    rows.append(dict(rows[14]))
    # A package price sent in the per-unit column.
    bad = next(r for r in rows if r["drug_name"] == "Dostrel 10 mg" and r["effective_date"] == "2026-07-01")
    bad["unit_price"] = round(bad["unit_price"] * 30, 4)
    return rows


def members(n: int = 900) -> list[dict]:
    rng = random.Random(7)
    return [
        {
            "member_id": f"M{100000 + i}",
            "member_name": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
            "birth_date": date(rng.randint(1945, 2008), rng.randint(1, 12), rng.randint(1, 28)).isoformat(),
            "zip": f"{rng.choice([941, 606, 787, 981, 100]):03d}{rng.randint(1, 99):02d}",
            "plan": rng.choices(PLANS, [57, 40, 3])[0],
        }
        for i in range(n)
    ]


def claims() -> list[dict]:
    rng = random.Random(11)
    people = members()
    rows = []
    for quarter, start, total in (("Q2", date(2026, 4, 1), 5200), ("Q3", date(2026, 7, 1), 5500)):
        for _ in range(total):
            i = rng.choices(range(len(DRUGS)), WEIGHTS[quarter])[0]
            name, _, _, _, price, per_day = DRUGS[i]
            days = rng.choice([28, 30, 30, 30, 90]) if per_day >= 1 else 28
            qty = max(1, round(per_day * days))
            fill = start + timedelta(days=rng.randint(0, 90))
            unit = price * (PRICE_RISE.get(name, 1.0) if quarter == "Q3" else 1.0)
            rows.append(
                {
                    "claim_id": f"C{len(rows) + 1:06d}",
                    "member_id": rng.choice(people)["member_id"],
                    "ndc": ndc11(i),
                    "fill_date": fill.isoformat(),
                    "days_supply": days,
                    "quantity": qty,
                    "paid_amount": round(qty * unit * rng.uniform(0.8, 0.84), 2),
                }
            )
    return rows
