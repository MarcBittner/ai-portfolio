"""Simplified per-destination rule sets. They are modelled on the kind of limits each channel publishes,
not copied from any live spec: the point is that one item can pass one channel and fail another."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .data import TAXONOMY

AVAILABILITY = {"in_stock", "out_of_stock", "preorder", "backorder"}
PRICE_RE = re.compile(r"^\d+(\.\d{2}) [A-Z]{3}$")
PROMO = re.compile(r"\b(free shipping|buy now|best|sale|cheap)\b", re.I)


@dataclass(frozen=True)
class Channel:
    key: str
    label: str
    title_max: int
    desc_min: int
    needs_category: bool
    no_promo: bool


CHANNELS = {
    "google": Channel("google", "Shopping feed A", 150, 1, True, True),
    "meta": Channel("meta", "Shopping feed B", 200, 1, False, False),
    "tiktok": Channel("tiktok", "Shopping feed C", 100, 20, False, True),
}


def gtin_valid(g: str) -> bool:
    if not g.isdigit() or len(g) not in (8, 12, 13, 14):
        return False
    body, check = g[:-1], int(g[-1])
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check


def check(row: dict, ch: Channel) -> list[dict]:
    """Return the rule violations of one item for one channel: {rule, field, detail}."""
    out: list[dict] = []

    def bad(rule: str, field: str, detail: str):
        out.append({"rule": rule, "field": field, "detail": detail})

    t = row["title"].strip()
    if not t:
        bad("title.missing", "title", "title is empty")
    elif len(t) > ch.title_max:
        bad("title.too_long", "title", f"{len(t)} characters, limit {ch.title_max}")
    if t and t.isupper() and len(t) > 6:
        bad("title.all_caps", "title", "title is all capitals")
    if ch.no_promo and PROMO.search(t):
        bad("title.promo", "title", "promotional wording in title")
    d = row["description"].strip()
    if len(d) < max(ch.desc_min, 1):
        bad("description.missing" if not d else "description.short", "description",
            "no description" if not d else f"{len(d)} characters, need {ch.desc_min}")
    if not PRICE_RE.match(row["price"].strip()):
        bad("price.format", "price", f"'{row['price']}' is not '12.34 USD'")
    if row["availability"].strip() not in AVAILABILITY:
        bad("availability.enum", "availability", f"'{row['availability']}' is not one of the allowed values")
    if not row["image_link"].startswith("https://"):
        bad("image.not_https", "image_link", "image link is not https")
    if not gtin_valid(row["gtin"].strip()):
        bad("gtin.checksum", "gtin", f"'{row['gtin']}' fails the check digit")
    if not row["brand"].strip():
        bad("brand.missing", "brand", "brand is empty")
    if ch.needs_category and row["category"].strip() not in TAXONOMY:
        bad("category.missing", "category", "no valid product category id")
    return out
