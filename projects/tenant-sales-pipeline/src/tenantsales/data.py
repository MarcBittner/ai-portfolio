"""Invented malls, stores and daily sales for three countries."""

import random
from datetime import date, timedelta

TONIGHT = date(2026, 12, 22)
MONTH_START = date(2026, 12, 1)
COUNTRIES = {"CL": ("Chile", "CLP", 950.0), "PE": ("Peru", "PEN", 3.75), "CO": ("Colombia", "COP", 4100.0)}
MALL_NAMES = {
    "CL": ["Santiago Norte", "Concepción Centro"],
    "PE": ["Lima Sur", "Arequipa Plaza"],
    "CO": ["Bogotá Occidente", "Medellín Parque"],
}
STORES_PER_MALL = 12


def malls() -> list[dict]:
    return [
        {"mall_id": f"{code}-{i}", "name": name, "country": code, "currency": COUNTRIES[code][1],
         "per_usd": COUNTRIES[code][2]}
        for code, names in MALL_NAMES.items()
        for i, name in enumerate(names, 1)
    ]


def stores() -> list[dict]:
    rng = random.Random("stores")
    out = []
    for mall in malls():
        for n in range(1, STORES_PER_MALL + 1):
            usual = rng.uniform(900, 6000) * mall["per_usd"]
            out.append({
                "store_id": f"{mall['mall_id']}-{n:02d}", "mall_id": mall["mall_id"], "country": mall["country"],
                "currency": mall["currency"], "usual_day": round(usual), "base_rent": round(usual * 1.6),
                "rent_pct": rng.choice([0.05, 0.06, 0.08]),
            })
    return out


def day_file(country: str, day: date) -> list[dict]:
    rng = random.Random(f"{country}:{day.isoformat()}")
    return [
        {"store_id": s["store_id"], "business_date": day.isoformat(), "currency": s["currency"],
         "net_sales": float(round(s["usual_day"] * rng.uniform(0.75, 1.3))), "tickets": rng.randint(40, 600)}
        for s in stores()
        if s["country"] == country
    ]


def history() -> list[dict]:
    days = [MONTH_START + timedelta(n) for n in range((TONIGHT - MONTH_START).days)]
    return [
        {k: row[k] for k in ("store_id", "business_date", "net_sales", "tickets")}
        for day in days
        for country in COUNTRIES
        for row in day_file(country, day)
    ]
