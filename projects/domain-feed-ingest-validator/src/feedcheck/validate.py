"""Row rules for a candidate data set. A feed is accepted only if the share of bad rows stays under the threshold."""

from __future__ import annotations

import ipaddress
import re
from collections import Counter
from datetime import UTC, datetime

from feedcheck.data import NOW

THRESHOLD = 0.02
EARLIEST = datetime(1985, 1, 1, tzinfo=UTC)
LABEL = re.compile(r"^[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?$")

RULES = {
    "domain_syntax": "Labels are letters, digits, hyphens and underscores (as in _dmarc), 63 characters at most; the whole name 253 at most.",
    "domain_case": "Names are lower case; upper case is normalised, not rejected.",
    "ip_valid": "The address is a valid IPv4 or IPv6 literal.",
    "seen_at_range": "First-seen time is after 1985 and not later than 1 December 2026, when these sample feeds were taken.",
    "registrar_present": "A registrar is named.",
    "duplicate": "The same domain, address and time appears once. Repeats are set aside, not counted as bad: the index ignores them.",
}


def normalise(rec: dict) -> dict:
    return {**rec, "domain": str(rec.get("domain", "")).strip().lower().rstrip(".")}


def _problems(rec: dict) -> list[str]:
    out = []
    raw = str(rec.get("domain", ""))
    d = raw.strip().rstrip(".")
    labels = d.lower().split(".")
    if not d or len(d) > 253 or not all(LABEL.match(x) for x in labels):
        out.append("domain_syntax")
    elif raw != raw.lower():
        out.append("domain_case")
    try:
        ipaddress.ip_address(rec.get("ip", ""))
    except ValueError:
        out.append("ip_valid")
    try:
        t = datetime.fromisoformat(rec.get("seen_at", ""))
        if t < EARLIEST or t > NOW:
            out.append("seen_at_range")
    except (ValueError, TypeError):
        out.append("seen_at_range")
    if not rec.get("registrar"):
        out.append("registrar_present")
    return out


def validate(records: list[dict], known_domains: set[str]) -> dict:
    counts: Counter = Counter()
    samples: dict[str, list[dict]] = {}
    clean: list[dict] = []
    seen_keys: set[tuple] = set()
    bad_rows = 0
    repeats = 0
    for rec in records:
        probs = _problems(rec)
        key = (str(rec.get("domain", "")).lower(), rec.get("ip"), rec.get("seen_at"))
        repeat = key in seen_keys
        if repeat:
            probs.append("duplicate")
        seen_keys.add(key)
        fatal = [p for p in probs if p not in ("domain_case", "duplicate")]
        for p in probs:
            counts[p] += 1
            samples.setdefault(p, [])
            if len(samples[p]) < 3:
                samples[p].append(rec)
        if fatal:
            bad_rows += 1
        elif repeat:
            repeats += 1
        else:
            clean.append(normalise(rec))
    n = len(records)
    rate = bad_rows / n if n else 1.0
    clean_domains = {r["domain"] for r in clean}
    new = clean_domains - known_domains
    accepted = rate <= THRESHOLD and n > 0
    return {
        "rows": n,
        "bad_rows": bad_rows,
        "repeats": repeats,
        "bad_rate": round(rate, 4),
        "threshold": THRESHOLD,
        "verdict": "accept" if accepted else "quarantine",
        "rules": [{"rule": k, "text": RULES[k], "count": counts.get(k, 0), "samples": samples.get(k, [])} for k in RULES],
        "clean_rows": len(clean),
        "distinct_domains": len(clean_domains),
        "new_domains": len(new),
        "already_known": len(clean_domains & known_domains),
        "added_value": round(len(new) / len(clean_domains), 3) if clean_domains else 0.0,
        "clean": clean,
    }
