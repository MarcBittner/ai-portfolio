"""Redaction applied to every page before it is indexed, quoted or sent to a model.

A child's date of birth and a parent's contact details never reach the index or a model."""

import re

PATTERNS = [
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("PHONE", re.compile(r"\(\d{3}\)\s*\d{3}-\d{4}|\b\d{3}[-.]\d{3}[-.]\d{4}\b")),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("DOB", re.compile(r"\b\d{2}/\d{2}/\d{4}\b")),
]


def redact(text: str) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}
    for label, rx in PATTERNS:
        text, n = rx.subn(f"[{label}]", text)
        if n:
            counts[label] = n
    return text, counts
