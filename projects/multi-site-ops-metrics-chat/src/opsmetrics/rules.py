"""Offline mapper from a question to a plan. The model path is checked against the same validator."""

from __future__ import annotations

import re

from .data import MONTHS
from .semantic import STATE_CODES

SYNONYMS = [
    ("claim_denial_rate", r"denial|denied|rejected claim|claims? rejected"),
    ("ar_over_90_share", r"over 90|90\+|90 days|aging|aged (a/?r|receivable)|\ba/?r\b"),
    ("no_show_rate", r"no[- ]?show|missed .*appointments?|failed appointment"),
    ("chair_utilization", r"chair|utili[sz]ation|operatory"),
    ("overtime_share", r"overtime|\bot\b"),
    ("collection_rate", r"collection rate|collected.*percent|percent.*collected"),
    ("collections", r"collections?|cash collected|collected"),
    ("production", r"production|revenue|billed"),
    ("new_patients", r"new patient|first visit"),
    ("appointments", r"appointments?|visits|bookings"),
]
STATE_NAMES = {"texas": "TX", "oklahoma": "OK", "colorado": "CO", "missouri": "MO", "iowa": "IA", "nebraska": "NE", "tennessee": "TN", "arizona": "AZ"}
MONTH_NAMES = ["january", "february", "march", "april", "may", "june", "july", "august"]
LOW = re.compile(r"\b(lowest|fewest|least|smallest|best|bottom|minimum)\b")


def _state(q: str) -> str | None:
    for name, code in STATE_NAMES.items():
        if name in q:
            return code
    m = re.search(r"\b(" + "|".join(c.lower() for c in STATE_CODES) + r")\b", q)
    return m.group(1).upper() if m else None


def _month(q: str) -> str | None:
    if "last month" in q:
        return MONTHS[-1]
    for i, name in enumerate(MONTH_NAMES):
        if re.search(rf"\b{name}\b", q):
            return MONTHS[i]
    return None


def to_plan(question: str) -> dict | None:
    q = question.lower()
    metric = next((m for m, pat in SYNONYMS if re.search(pat, q)), None)
    if metric is None:
        return None
    group = None
    if re.search(r"\bby state\b|each state|per state|which states?|every state", q):
        group = "state"
    elif re.search(r"by month|per month|trend|over time|month by month|each month", q):
        group = "month"
    elif re.search(r"which practices?|top \d+|worst|best|highest|lowest|each practice|by practice|per practice|rank|offices", q):
        group = "practice"
    order = "asc" if LOW.search(q) else "desc"
    top = re.search(r"(?:top|bottom|worst|best)\s+(\d+)", q)
    limit = min(int(top.group(1)), 20) if top else None
    return {"metric": metric, "group_by": group, "state": _state(q), "month": _month(q), "order": order, "limit": limit}
