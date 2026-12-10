"""Guardrails every pod's traffic passes through: sensitive-data redaction in, safety checks out."""

from __future__ import annotations

import re

PATTERNS = {
    "SSN": r"\b\d{3}-\d{2}-\d{4}\b",
    "EMAIL": r"\b[\w.+-]+@[\w-]+\.[\w.]+\b",
    "PHONE": r"\b\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b",
    "DOB": r"\b(?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12]\d|3[01])/(?:19|20)\d{2}\b",
    "MEMBER_ID": r"\bMBR-\d{6,}\b",
    "RX_NUMBER": r"\bRX#?\s?\d{6,}\b",
}

PRICES = {
    ("atorvastatin", "northside pharmacy"): 9.40,
    ("atorvastatin", "corner drug"): 12.15,
    ("metformin", "northside pharmacy"): 4.00,
    ("metformin", "corner drug"): 6.75,
    ("sertraline", "northside pharmacy"): 11.20,
    ("sertraline", "corner drug"): 8.90,
}

DOSING = re.compile(r"\b(take|double|skip|increase|reduce|stop taking)\b[^.]*\b(\d+\s?mg|dose|doses|tablets?|pills?)\b", re.I)
SAFE_DOSING = "I can't advise on doses. Please ask your pharmacist or prescriber."


def redact(text: str) -> tuple[str, list[str]]:
    found = []
    for kind, pattern in PATTERNS.items():
        text, n = re.subn(pattern, f"[{kind}]", text, flags=re.I)
        found += [kind] * n
    return text, found


def stated_prices(text: str) -> list[float]:
    return [float(x) for x in re.findall(r"\$(\d+(?:\.\d{1,2})?)", text)]


def check_output(reply: str) -> list[str]:
    problems = []
    if DOSING.search(reply):
        problems.append("dosing advice")
    unknown = [p for p in stated_prices(reply) if p not in PRICES.values()]
    if unknown:
        problems.append(f"price not in the price table: ${unknown[0]:.2f}")
    return problems
