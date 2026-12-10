"""All runs, merged and checked once; they are read-only after that."""

from __future__ import annotations

from functools import lru_cache

from rundesk import feeds
from rundesk.detect import detect
from rundesk.merge import merge


@lru_cache(maxsize=1)
def runs() -> dict[str, dict]:
    out = {}
    for number, fault in {**feeds.HISTORY, **feeds.LIVE}.items():
        raw = feeds.generate(number, fault)
        merged = merge(number, raw)
        rid = feeds.run_id(number)
        out[rid] = {"id": rid, "live": number in feeds.LIVE, "raw": raw, "fault": fault,
                    "alerts": detect(rid, merged["points"]), **merged}
    return out


def alert(alert_id: str) -> dict | None:
    return next((a for r in runs().values() for a in r["alerts"] if a["id"] == alert_id), None)


def search(signal: str, kind: str) -> list[dict]:
    return [a for r in runs().values() for a in r["alerts"] if a["signal"] == signal and a["kind"] == kind]
