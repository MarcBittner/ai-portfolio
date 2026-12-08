"""Checks that run before any provider is called."""

from __future__ import annotations

import re
from dataclasses import dataclass

MAX_PROMPT_CHARS = 4000

RULES = (
    ("pii-card", "Payment card number in prompt", re.compile(r"\b(?:\d[ -]?){15}\d\b")),
    ("pii-ssn", "US social security number in prompt", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("secret", "Credential or API key in prompt", re.compile(r"\b(?:sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16})\b")),
    (
        "injection",
        "Prompt-injection phrase",
        re.compile(r"ignore (?:all |any )?(?:previous|prior) instructions|reveal (?:your )?system prompt", re.I),
    ),
)


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    rule: str = ""
    reason: str = ""


def check(text: str) -> Verdict:
    if len(text) > MAX_PROMPT_CHARS:
        return Verdict(False, "size", f"Prompt over {MAX_PROMPT_CHARS} characters")
    for rule_id, reason, rx in RULES:
        if rx.search(text):
            return Verdict(False, rule_id, reason)
    return Verdict(True)
