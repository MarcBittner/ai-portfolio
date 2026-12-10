"""Personal data is replaced with placeholders before any text goes to a model."""

from __future__ import annotations

import re

_PATTERNS = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]*\w")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){12,18}\d\b")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("PHONE", re.compile(r"(?<![\w-])(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")),
]
PLACEHOLDER = re.compile(r"\[(?:EMAIL|CARD|SSN|PHONE)_\d+\]")


def _luhn(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()][::-1]
    total = sum(d if i % 2 == 0 else (d * 2 - 9 if d > 4 else d * 2) for i, d in enumerate(digits))
    return total % 10 == 0


def redact(text: str) -> tuple[str, list[dict]]:
    found: list[dict] = []
    for kind, pattern in _PATTERNS:
        def swap(m: re.Match, kind: str = kind) -> str:
            # order and tracking numbers are long digit runs too; only Luhn-valid runs are cards
            if kind == "CARD" and not _luhn(m.group()):
                return m.group()
            tag = f"[{kind}_{sum(f['kind'] == kind for f in found) + 1}]"
            found.append({"kind": kind, "placeholder": tag})
            return tag

        text = pattern.sub(swap, text)
    return text, found
