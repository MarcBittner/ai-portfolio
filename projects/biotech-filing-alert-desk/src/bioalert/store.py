from __future__ import annotations

from . import pipeline
from .data import ITEMS

KEYS = ("id", "kind", "source", "published", "text")
RECORDS = pipeline.run([dict(zip(KEYS, t, strict=True)) for t in ITEMS])
LIST_KEYS = ("id", "kind", "source", "published", "title", "ticker", "company", "entity_status", "event", "severity", "flags",
             "duplicate_of")


def get(item_id: str) -> dict | None:
    return RECORDS.get(item_id)


def row(rec: dict) -> dict:
    return {k: rec[k] for k in LIST_KEYS} | {"n_duplicates": len(rec["duplicates"])}


def detail(rec: dict) -> dict:
    return {k: v for k, v in rec.items() if k != "note"}


def search(min_severity: str = "low", ticker: str = "", event: str = "", limit: int = 50) -> list[dict]:
    floor = pipeline.SEVERITY.index(min_severity) if min_severity in pipeline.SEVERITY else 0
    rows = [r for r in RECORDS.values() if r["duplicate_of"] is None and pipeline.SEVERITY.index(r["severity"]) >= floor
            and (not ticker or r["ticker"] == ticker.upper()) and (not event or r["event"] == event)]
    rows.sort(key=lambda r: r["published"], reverse=True)
    return [row(r) for r in rows[:max(1, min(limit, 100))]]
