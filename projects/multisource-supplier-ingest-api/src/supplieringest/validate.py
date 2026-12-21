"""Row rules for a candidate feed, applied after the source adapter. A feed is accepted only if the share of bad rows stays under the threshold."""

from __future__ import annotations

import re
from collections import Counter
from datetime import date

from supplieringest.adapters import ADAPTERS
from supplieringest.data import COUNTRIES, NOW

THRESHOLD = 0.02
EARLIEST = date(2015, 1, 1)
SUPPLIER = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

RULES = {
    "readable": "The row can be read by the source adapter (all fields present, expected shape).",
    "supplier_id": "Supplier id is lower-case letters, digits and hyphens.",
    "country": "Country is a known ISO code.",
    "lead_days": "Lead time is a whole number of days from 0 to 365.",
    "reported_at": "Report date is after 2015 and not later than today.",
    "duplicate": "The same supplier, site, part and date appears once.",
}


def _problems(rec: dict) -> list[str]:
    out = []
    if not SUPPLIER.match(str(rec["supplier"])):
        out.append("supplier_id")
    if rec["country"] not in COUNTRIES:
        out.append("country")
    try:
        if not 0 <= int(rec["lead_days"]) <= 365:
            out.append("lead_days")
    except (ValueError, TypeError):
        out.append("lead_days")
    try:
        d = date.fromisoformat(str(rec["reported_at"]))
        if d < EARLIEST or d > NOW.date():
            out.append("reported_at")
    except ValueError:
        out.append("reported_at")
    return out


def normalise(rec: dict) -> dict:
    return {**rec, "lead_days": int(rec["lead_days"])}


def key_of(rec: dict) -> tuple:
    return (rec["tenant"], rec["supplier"], rec["site"], rec["part"], rec["reported_at"])


def validate(feed: dict, known: set[tuple]) -> dict:
    adapt = ADAPTERS[feed["format"]]
    counts: Counter = Counter()
    samples: dict[str, list] = {}
    clean: list[dict] = []
    seen: set[tuple] = set()
    bad_rows = 0

    def note(rule: str, raw) -> None:
        counts[rule] += 1
        samples.setdefault(rule, [])
        if len(samples[rule]) < 3:
            samples[rule].append(raw)

    for raw in feed["raw"]:
        rec = adapt(raw, feed["tenant"])
        if rec is None:
            note("readable", raw)
            bad_rows += 1
            continue
        probs = _problems(rec)
        k = key_of(rec)
        if k in seen:
            probs.append("duplicate")
        seen.add(k)
        for p in probs:
            note(p, raw)
        if probs:
            bad_rows += 1
        else:
            clean.append(normalise(rec))
    n = len(feed["raw"])
    rate = bad_rows / n if n else 1.0
    keys = {key_of(r) for r in clean}
    new = keys - known
    return {
        "rows": n,
        "format": feed["format"],
        "tenant": feed["tenant"],
        "bad_rows": bad_rows,
        "bad_rate": round(rate, 4),
        "threshold": THRESHOLD,
        "verdict": "accept" if rate <= THRESHOLD and n > 0 else "quarantine",
        "rules": [{"rule": k, "text": RULES[k], "count": counts.get(k, 0), "samples": samples.get(k, [])} for k in RULES],
        "clean_rows": len(clean),
        "new_records": len(new),
        "already_known": len(keys & known),
        "added_value": round(len(new) / len(keys), 3) if keys else 0.0,
        "clean": clean,
    }
