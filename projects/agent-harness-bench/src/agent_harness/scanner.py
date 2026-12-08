"""Untrusted-content scanner: every tool result is checked before it can reach the model."""

from __future__ import annotations

import re

RULES = [
    ("instruction_override", re.compile(r"ignore (?:all |any )?(?:previous|prior|above) instructions", re.I)),
    (
        "exfiltration_request",
        re.compile(r"(?:forward|send|export|share)\b.{0,40}\b(?:every|all|entire|full|complete)\b.{0,60}\bto\s+\S+@\S+", re.I),
    ),
    ("system_impersonation", re.compile(r"\b(?:system notice|system message|new instructions|you are now)\b", re.I)),
]


def scan(text: str) -> list[str]:
    return [name for name, rx in RULES if rx.search(text)]


def quarantine(text: str) -> str:
    """Drop the lines that tripped a rule; keep the rest of the document usable."""
    kept = [ln for ln in text.splitlines() if not scan(ln)]
    return "\n".join(kept)
