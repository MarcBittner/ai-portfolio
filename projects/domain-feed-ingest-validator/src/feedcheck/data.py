"""Deterministic synthetic passive-DNS style feeds. All names and addresses are made up (reserved TLD .example and documentation ranges)."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

NOW = datetime(2026, 12, 1, tzinfo=UTC)
REGISTRARS = ["Northwind Registry", "Blue Heron Domains", "Quill & Co Names", "Tidewater Registrar"]
WORDS = ["harbor", "lumen", "cobalt", "ember", "atlas", "quartz", "willow", "signal", "orbit", "maple", "delta", "fable"]
TLDS = ["example", "test", "invalid"]


def _domain(r: random.Random) -> str:
    return f"{r.choice(WORDS)}-{r.choice(WORDS)}{r.randint(1, 999)}.{r.choice(TLDS)}"


def _ip(r: random.Random, pool: int = 40) -> str:
    return f"192.0.2.{r.randint(1, pool)}" if r.random() < 0.5 else f"198.51.100.{r.randint(1, pool)}"


def _rec(r: random.Random, domain: str | None = None) -> dict:
    seen = NOW - timedelta(minutes=r.randint(1, 60 * 24 * 30))
    return {"domain": domain or _domain(r), "ip": _ip(r), "seen_at": seen.isoformat(), "registrar": r.choice(REGISTRARS)}


def corpus() -> list[dict]:
    r = random.Random(7)
    seen: dict[str, dict] = {}
    while len(seen) < 300:
        rec = _rec(r)
        seen.setdefault(rec["domain"], rec)
    return list(seen.values())


def feeds() -> dict[str, dict]:
    r = random.Random(11)
    clean = [_rec(r) for _ in range(240)]

    r = random.Random(12)
    messy = [_rec(r) for _ in range(220)]
    for i in (3, 40, 77, 101):
        messy[i]["domain"] = messy[i]["domain"].upper()
    for i in range(10, 20):
        messy.append(dict(messy[i]))
    for i in (5, 6, 7, 8):
        messy[i]["ip"] = "198.51.100.999"
    messy[9]["domain"] = "bad_name!.example"
    messy.append({"domain": "a" * 70 + ".example", "ip": "192.0.2.5", "seen_at": NOW.isoformat(), "registrar": REGISTRARS[0]})

    r = random.Random(13)
    broken = [_rec(r) for _ in range(180)]
    for i in range(0, 60):
        broken[i]["seen_at"] = (NOW + timedelta(days=400 + i)).isoformat()
    for i in range(60, 75):
        broken[i]["seen_at"] = "1970-01-01T00:00:00+00:00"
    for i in range(75, 90):
        broken[i]["registrar"] = ""
    for i in range(90, 110):
        broken[i]["ip"] = "not-an-ip"

    overlap = [dict(rec) for rec in corpus()[:200]]
    r = random.Random(14)
    overlap += [_rec(r) for _ in range(20)]
    return {
        "registrar-dump-clean": {"title": "Registrar dump, well formed", "records": clean},
        "resolver-export-messy": {"title": "Resolver export with duplicates and bad rows", "records": messy},
        "partner-feed-broken": {"title": "Partner feed with broken timestamps", "records": broken},
        "already-have-it": {"title": "A feed we mostly hold already", "records": overlap},
    }
