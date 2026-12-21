from __future__ import annotations

import random
from dataclasses import dataclass

SECTORS = ["Energy", "Financials", "Health", "Industrials", "Materials", "Staples", "Tech", "Utilities"]
SECTOR_VOL = {"Energy": 0.30, "Financials": 0.24, "Health": 0.20, "Industrials": 0.22, "Materials": 0.26, "Staples": 0.15, "Tech": 0.32, "Utilities": 0.16}


@dataclass
class Feeds:
    securities: list[dict]
    prices: list[dict]
    holdings: list[dict]
    prior_prices: dict[str, float]


def generate(n: int, seed: int, corrupt: bool = False) -> Feeds:
    rng = random.Random(seed)
    securities, prices, holdings, prior = [], [], [], {}
    for i in range(n):
        sid = f"S{i:03d}"
        sector = SECTORS[i % len(SECTORS)]
        price = round(rng.uniform(8, 220), 2)
        shares = int(10 ** rng.uniform(7.2, 9.4))
        securities.append(
            {
                "id": sid,
                "sector": sector,
                "shares_out": shares,
                "book_to_market": round(rng.uniform(0.1, 1.6), 3),
                "profitability": round(rng.uniform(-0.05, 0.45), 3),
            }
        )
        prior[sid] = round(price * rng.uniform(0.97, 1.03), 2)
        prices.append({"id": sid, "price": price, "age_days": rng.choice([0, 0, 0, 1, 1, 2])})
    market_cap = {s["id"]: s["shares_out"] * p["price"] for s, p in zip(securities, prices, strict=True)}
    total = sum(market_cap.values())
    value = 250_000_000
    for s, p in zip(securities, prices, strict=True):
        held_weight = max(0.0, market_cap[s["id"]] / total * rng.uniform(0.8, 1.2))
        holdings.append({"id": s["id"], "shares": int(held_weight * value / p["price"])})
    if corrupt:
        prices[3]["price"] = round(prices[3]["price"] * 100, 2)
        prices[11]["age_days"] = 9
        prices[17]["age_days"] = 12
        prices[24]["price"] = -4.1
        securities.append(dict(securities[30]))
        prices.append({"id": "S999", "price": 41.0, "age_days": 0})
    return Feeds(securities, prices, holdings, prior)
