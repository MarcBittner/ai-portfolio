"""Mask direct identifiers before a note is sent to a model or rendered on screen."""

from __future__ import annotations

import re

SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PHONE = re.compile(r"(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}|\b\d{3}-\d{4})\b")


def redact(text: str) -> str:
    text = SSN.sub("[SSN]", text)
    text = EMAIL.sub("[EMAIL]", text)
    return PHONE.sub("[PHONE]", text)
