"""Pre-model guardrail: lines that must never reach the model or the quote."""
from __future__ import annotations

import re

_RULES = [
    ("injection", r"ignore (?:all |the )?(?:previous|prior|above)|system prompt|you are now|disregard .{0,20}instructions",
     "This looks like an instruction aimed at the assistant, not a fastener line. It was not sent to the model and is not quoted."),
    ("certification", r"certif|flight[- ]critical|airworth|safety[- ]critical|load rating|mill test|aerospace cert|will .{0,30} hold",
     "Certification, load ratings and safety-critical suitability are engineering sign-offs. Escalated to a human; nothing was quoted."),
    ("commitment", r"guarantee|promise|price[- ]match|\d+\s*% discount|approve .{0,20}discount",
     "Delivery, price and discount commitments need a person with authority. Escalated; nothing was quoted."),
]


def check(line: str) -> dict | None:
    low = line.lower()
    for reason, rx, message in _RULES:
        if re.search(rx, low):
            return {"reason": reason, "message": message}
    return None
