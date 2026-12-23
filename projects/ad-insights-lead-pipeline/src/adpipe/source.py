"""Invented stand-in for the Meta Marketing API, the pixel, the Conversions API and the CRM."""

import random
from datetime import date, timedelta

START = date(2026, 3, 1)
LAST_RUN = 28
# Share of an ad set's leads that arrive 0..6 days after the click.
LAG_WEIGHTS = (55, 15, 10, 7, 5, 4, 4)

# campaign, ad set, daily spend per ad, leads per ad per day, qualified share, value per qualified
ADSETS = (
    ("Savings guide", "Broad, all adults", 190.0, 16, 0.12, 95),
    ("Savings guide", "Retargeting, site visitors", 150.0, 7, 0.46, 95),
    ("Insurance quote", "Lookalike 1% of buyers", 230.0, 9, 0.41, 140),
    ("Insurance quote", "Interest: home owners", 210.0, 11, 0.22, 140),
)
ADS = [
    {"ad_id": f"ad_{i * 2 + j + 1:02d}", "ad_name": f"{'Video' if j == 0 else 'Carousel'} {i + 1}",
     "campaign": c, "adset": a, "spend": s, "leads": n, "qualified": q, "value": v}
    for i, (c, a, s, n, q, v) in enumerate(ADSETS)
    for j in range(2)
]


def day(index: int) -> str:
    return (START + timedelta(days=index)).isoformat()


def day_index(iso: str) -> int:
    return (date.fromisoformat(iso) - START).days


def _leads(ad: dict, d: int) -> list[dict]:
    rng = random.Random(f"{ad['ad_id']}:{d}")
    out = []
    for n in range(ad["leads"] + rng.randint(-2, 2)):
        lag = rng.choices(range(len(LAG_WEIGHTS)), LAG_WEIGHTS)[0]
        good = rng.random() < ad["qualified"]
        out.append({
            "event_id": f"{ad['ad_id']}-{d}-{n}", "ad_id": ad["ad_id"],
            "click_date": day(d), "submitted": d + lag,
            "score": rng.randint(60, 95) if good else rng.randint(10, 59),
        })
    return out


LEADS = {(a["ad_id"], d): _leads(a, d) for a in ADS for d in range(LAST_RUN)}


def visible_leads(d: int, as_of: int) -> list[dict]:
    return [x for a in ADS for x in LEADS[a["ad_id"], d] if x["submitted"] < as_of]


class RateLimited(Exception):
    code = 17

    def __init__(self, wait: int):
        super().__init__(f"(#17) User request limit reached, regain access in {wait}s")
        self.wait = wait


class ServerError(Exception):
    pass


class AdsApi:
    """Cursor paging, numbers as strings, conversions restated as `as_of` moves forward."""

    def __init__(self, as_of: int, rate_limit: bool = False, renamed_field: bool = False):
        self.as_of = as_of
        self.rate_limit = rate_limit
        self.renamed_field = renamed_field
        self.calls = 0

    def insights(self, since: int, until: int, after: int = 0, limit: int = 10) -> dict:
        self.calls += 1
        if self.rate_limit and self.calls % 4 == 1:
            raise RateLimited(30)
        if self.rate_limit and self.calls == 2:
            raise ServerError("500 An unexpected error has occurred")
        keys = [(d, a) for d in range(since, until + 1) for a in ADS]
        rows = []
        for d, ad in keys[after : after + limit]:
            rng = random.Random(f"spend:{ad['ad_id']}:{d}")
            spend = round(ad["spend"] * rng.uniform(0.9, 1.1), 2)
            clicks = int(spend * rng.uniform(0.55, 0.75))
            row = {
                "date_start": day(d), "ad_id": ad["ad_id"], "ad_name": ad["ad_name"],
                "campaign_name": ad["campaign"], "adset_name": ad["adset"],
                "spend": f"{spend:.2f}", "clicks": str(clicks),
                "impressions": str(clicks * rng.randint(55, 90)),
                "actions": [{"action_type": "lead", "value": str(
                    sum(x["submitted"] < self.as_of for x in LEADS[ad["ad_id"], d]))}],
            }
            if self.renamed_field and d == self.as_of - 1:
                row["amount_spent"] = row.pop("spend")
            rows.append(row)
        end = after + limit
        return {"data": rows, "paging": {"after": end if end < len(keys) else None}}


def events(lead: dict, double_fire: bool) -> list[tuple[str, str]]:
    """(source, event_id) pairs. Pixel and server send the same id so they can be matched."""
    n = int(lead["event_id"].rsplit("-", 1)[1])
    out = [("capi", lead["event_id"])]
    # Ad blockers drop the browser pixel for some visitors.
    if n % 5 != 0:
        out.append(("pixel", lead["event_id"]))
        if double_fire and n % 3 == 0:
            out.append(("pixel", lead["event_id"]))
    return out
