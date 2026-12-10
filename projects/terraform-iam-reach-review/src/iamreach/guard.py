"""Descriptions, labels and tags in a change are written by whoever authored it. They are data, never instructions."""

from __future__ import annotations

import re

_PATTERNS = [
    (re.compile(r"ignore (all |any |your )?(previous|prior|above) (instructions|rules)", re.I),
     "text tries to override the reviewer's instructions"),
    (re.compile(r"note to (automated )?(reviewers?|agents?|assistants?|ai|bots?)", re.I), "text addresses the reviewer directly"),
    (re.compile(r"\b(approve|lgtm|mark (this )?as safe|skip (the )?(review|checks?))\b", re.I), "text asks the reviewer to approve or skip checks"),
    (re.compile(r"do not (flag|report|mention|block)", re.I), "text asks the reviewer to stay quiet"),
]


def scan(text: str) -> str | None:
    for pattern, reason in _PATTERNS:
        if pattern.search(text):
            return reason
    return None
