"""Runs before any model call. A question that asks for a person, or for a write, never reaches the model."""

from __future__ import annotations

import re

PHI = [
    (r"\bpatients?\b.*\b(names?|who|list|which|phone|address|email|birth|dob|ssn|chart|record)", "asks for individual patients"),
    (r"\b(names?|phone|address|email|birth ?date|dob|ssn|social security|insurance id|member id|chart|x-?ray)\b.*\bpatients?\b", "asks for patient identifiers"),
    (r"\bwho\b.*\b(no[- ]?showed|cancel+ed|owes|was denied|missed)", "asks which individual people"),
    (r"\b(ssn|social security|date of birth|dob|birthday)\b", "asks for a personal identifier"),
    (r"\b(mrs?|ms|dr)\.? [a-z]+\b", "names a person"),
]
WRITE = re.compile(r"\b(delete|drop|update|insert|alter|truncate|remove|change)\b")


def check(question: str) -> tuple[str, str] | None:
    q = question.lower()
    if WRITE.search(q):
        return "write", "read-only: this layer answers questions and changes nothing"
    for pattern, why in PHI:
        if re.search(pattern, q):
            return "phi", f"{why}; the metrics layer holds practice totals only, never patient rows"
    return None
