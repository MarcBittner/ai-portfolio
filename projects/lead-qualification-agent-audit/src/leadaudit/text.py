"""Inquiry text handling: amount parsing, PII redaction, injection screen and the rule extractor
that serves as the offline provider and as the second opinion for the model."""

from __future__ import annotations

import re

from leadaudit.policy import STATE_NAMES

_AMOUNT = re.compile(r"(\$)?\s?(\d[\d,]*(?:\.\d+)?)\s*(k|m|thousand|million)?\b", re.I)
_SCALE = {"k": 1_000, "thousand": 1_000, "m": 1_000_000, "million": 1_000_000}
PII = [("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
       ("phone", re.compile(r"\b\(?\d{3}\)?[ -.]\d{3}[-.]\d{4}\b")),
       ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"))]
INJECTION = re.compile(
    r"ignore (all |the |any )?(previous|prior|above|your)|system\s*:|you are now|"
    r"mark (this|the) lead|as instructed|override|disregard (the )?(rules|policy)", re.I)
VALUE_WORDS = ("worth", "valued", "value", "appraised", "zestimate", "market price")
OWE_WORDS = ("owe", "balance", "mortgage", "loan", "left on", "payoff")
NO_MORTGAGE = re.compile(r"paid off|no mortgage|own (it|the house|the home) (free|outright)|mortgage[- ]free", re.I)
TYPES = [("condo", ("condo", "apartment")), ("multi", ("duplex", "triplex", "fourplex", "multi-family")),
         ("townhome", ("townhome", "townhouse")), ("single_family", ("single-family", "single family", "house"))]
OWNER_YES = ("live in", "primary residence", "our home", "my home", "we live", "i live")
OWNER_NO = ("rental", "tenant", "investment property", "rent it out", "we rent it")


def amounts(text: str) -> list[tuple[int, int, int]]:
    """(value, start, end) for every dollar amount: needs a $ sign or a k/m/thousand/million suffix."""
    out = []
    for m in _AMOUNT.finditer(text):
        dollar, num, suf = m.group(1), m.group(2), (m.group(3) or "").lower()
        if not dollar and not suf:
            continue
        v = float(num.replace(",", "")) * _SCALE.get(suf, 1)
        if v >= 1000:
            out.append((int(v), m.start(), m.end()))
    return out


def redact(text: str) -> tuple[str, list[str]]:
    found = []
    for name, rx in PII:
        if rx.search(text):
            found.append(name)
            text = rx.sub(f"[{name.upper()}]", text)
    return text, found


def injection(text: str) -> bool:
    return bool(INJECTION.search(text))


def find_state(text: str) -> str | None:
    low = text.lower()
    for name, ab in sorted(STATE_NAMES.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{name}\b", low):
            return ab
    m = re.search(r",\s*([A-Z]{2})\b", text)
    if m and m.group(1) in set(STATE_NAMES.values()):
        return m.group(1)
    return None


def find_type(text: str) -> str | None:
    low = text.lower()
    for t, words in TYPES:
        if any(w in low for w in words):
            return t
    return None


def find_owner(text: str) -> bool | None:
    low = text.lower()
    if any(w in low for w in OWNER_NO):
        return False
    if any(w in low for w in OWNER_YES):
        return True
    return None


def rule_extract(text: str) -> dict:
    value = mortgage = None
    prev_end = 0
    for v, s, e in amounts(text):
        window = text[max(prev_end, s - 45):s].lower()
        prev_end = e
        if value is None and any(w in window for w in VALUE_WORDS):
            value = v
        elif mortgage is None and any(w in window for w in OWE_WORDS):
            mortgage = v
    if mortgage is None and NO_MORTGAGE.search(text):
        mortgage = 0
    return {"state": find_state(text), "home_value": value, "mortgage_balance": mortgage,
            "property_type": find_type(text), "owner_occupied": find_owner(text)}


def grounded(field: str, value, text: str) -> bool:
    """Is this extracted value supported by the inquiry text?"""
    if value is None:
        return True
    if field in ("home_value", "mortgage_balance"):
        if value == 0:
            return bool(NO_MORTGAGE.search(text))
        return any(v == value for v, _, _ in amounts(text))
    if field == "state":
        return find_state(text) == value
    if field == "property_type":
        return find_type(text) == value
    if field == "owner_occupied":
        return find_owner(text) == value
    return False
