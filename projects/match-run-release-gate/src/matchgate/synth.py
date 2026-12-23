"""Invented company and person records from four sources, with the true entity of each kept aside for scoring."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

SOURCES = ("crm", "registry", "web_crawl", "vendor_feed")
TRUST = {"registry": 0.95, "crm": 0.85, "vendor_feed": 0.60, "web_crawl": 0.50}
FIELDS = {
    "company": ("name", "domain", "city", "industry", "employees", "phone"),
    "person": ("name", "email", "city", "title", "employer", "phone"),
}

STEMS = ["Aldergate", "Brightwater", "Cinderpeak", "Dunmore", "Elmfield", "Fernhollow", "Glasswing", "Harborline", "Ironvale", "Juniper", "Kestrel", "Larkspur", "Meridale", "Northbeam", "Oakridge", "Pinecrest", "Quillon", "Ravenport", "Silverbirch", "Thornfield", "Umberly", "Vantage", "Westmere", "Yarrow", "Zephyrine", "Amberly", "Blackthorn", "Copperleaf", "Driftwood", "Emberton", "Foxglove", "Granitehill", "Hollowell", "Inkwell", "Jasperline", "Kingsmill", "Lumenfield", "Mossbank"]
SUFFIXES = ("Analytics", "Logistics", "Systems", "Foods", "Health", "Robotics")
CITIES = ("Austin", "Denver", "Boston", "Chicago", "Seattle", "Atlanta", "Toronto", "Dublin")
INDUSTRIES = ("Software", "Freight", "Food production", "Healthcare", "Manufacturing")
TITLES = ("VP Sales", "Data Engineer", "Head of Marketing", "Account Executive", "CTO", "Operations Lead")
FIRSTS = (
    ("Robert", "Bob"), ("Katherine", "Kate"), ("Michael", "Mike"), ("Elizabeth", "Liz"), ("William", "Will"),
    ("Jennifer", "Jen"), ("Daniel", "Dan"), ("Priya", "Priya"), ("Mateo", "Mateo"), ("Amara", "Amara"),
)
LASTS = ["Abara", "Bergstrom", "Castellan", "Delacroix", "Eastwood", "Farrow", "Galindo", "Hartnell", "Ibsen", "Joshi", "Kowalski", "Lindqvist", "Marchetti", "Nakamura", "Okafor", "Petrov", "Quimby", "Rosales", "Sandhu", "Thackeray"]


@dataclass(frozen=True)
class Record:
    id: str
    kind: str
    source: str
    segment: str
    truth: str
    values: dict[str, str | None] = field(hash=False)
    age_days: int | None = None


def _typo(rng: random.Random, text: str) -> str:
    i = rng.randrange(1, max(2, len(text) - 2))
    return text[:i] + text[i + 1] + text[i] + text[i + 2 :]


def _companies(rng: random.Random) -> list[dict]:
    out = []
    for i, stem in enumerate(STEMS):
        suffix = SUFFIXES[i % len(SUFFIXES)]
        out.append(
            {
                "name": f"{stem} {suffix}",
                "domain": f"{stem.lower()}{suffix.lower()}.example",
                "city": rng.choice(CITIES),
                "industry": rng.choice(INDUSTRIES),
                "employees": str(rng.randrange(20, 4000)),
                "phone": f"+1 555 01{i:02d} {rng.randrange(1000, 9999)}",
                "segment": "enterprise" if i % 3 == 0 else "mid-market",
            }
        )
    # Subsidiaries: their own company, but on the parent's web domain.
    for parent in out[:12:2]:
        stem = parent["name"].split()[0]
        out.append(
            parent
            | {
                "name": f"{stem} Capital",
                "city": rng.choice([c for c in CITIES if c != parent["city"]]),
                "industry": "Financial services",
                "employees": str(rng.randrange(5, 60)),
                "phone": f"+1 555 02{len(out):02d} {rng.randrange(1000, 9999)}",
                "segment": "subsidiary",
            }
        )
    return out


def _people(rng: random.Random, companies: list[dict]) -> list[dict]:
    out = []
    for i in range(70):
        first, nick = FIRSTS[i % len(FIRSTS)]
        last = LASTS[(i * 7 + i // 20) % len(LASTS)]
        employer = companies[(i * 5) % len(STEMS)]
        out.append(
            {
                "name": f"{first} {last}",
                "nick": f"{nick} {last}",
                "email": f"{first[0].lower()}{last.lower()}@{employer['domain']}",
                "city": rng.choice(CITIES),
                "title": rng.choice(TITLES),
                "employer": employer["name"],
                "phone": f"+1 555 03{i:02d} {rng.randrange(1000, 9999)}",
                "segment": "enterprise" if employer["segment"] == "enterprise" else "mid-market",
            }
        )
    return out


def _variant(rng: random.Random, kind: str, source: str, entity: dict) -> dict[str, str | None]:
    values: dict[str, str | None] = {f: entity[f] for f in FIELDS[kind]}
    if kind == "company":
        if source == "registry":
            values["name"] = f"{entity['name']}, Inc."
            values["domain"] = entity["domain"] if rng.random() < 0.6 else None
        elif source == "web_crawl":
            values["name"] = entity["name"].upper() if rng.random() < 0.4 else _typo(rng, entity["name"])
            values["employees"] = str(int(entity["employees"]) + rng.randrange(-15, 40))
        elif source == "vendor_feed":
            values["name"] = entity["name"].split()[0] if rng.random() < 0.45 else entity["name"]
            values["domain"] = entity["domain"] if rng.random() < 0.6 else None
    else:
        if source == "web_crawl":
            values["name"] = entity["nick"]
            values["email"] = None
        elif source == "vendor_feed":
            values["name"] = _typo(rng, entity["name"]) if rng.random() < 0.35 else entity["name"]
            values["email"] = entity["email"] if rng.random() < 0.5 else None
        elif source == "registry":
            values["phone"] = None
    for f in FIELDS[kind]:
        if f != "name" and values[f] is not None and rng.random() < 0.07:
            values[f] = None
        # The vendor feed sends an empty string where it has nothing.
        if source == "vendor_feed" and f not in ("name", "domain", "email") and rng.random() < 0.3:
            values[f] = ""
    return values


def build(seed: int = 11) -> list[Record]:
    rng = random.Random(seed)
    companies = _companies(rng)
    groups = (("company", companies, "C"), ("person", _people(rng, companies), "P"))
    records: list[Record] = []
    for kind, entities, prefix in groups:
        for n, entity in enumerate(entities):
            sources = ["crm"]
            sources += [s for s, p in (("registry", 0.6), ("web_crawl", 0.55), ("vendor_feed", 0.7)) if rng.random() < p]
            for source in sources:
                records.append(
                    Record(
                        id=f"{prefix}{len(records) + 1001}",
                        kind=kind,
                        source=source,
                        segment=entity["segment"],
                        truth=f"{prefix}-true-{n}",
                        values=_variant(rng, kind, source, entity),
                        # The vendor feed stamps some rows with its load date and leaves the rest undated.
                        age_days=rng.choice((None, 1, 2, 3)) if source == "vendor_feed" else rng.randrange(5, 700),
                    )
                )
    return records
