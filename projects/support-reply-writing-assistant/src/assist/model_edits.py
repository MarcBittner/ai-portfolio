"""A language model proposes edits; code decides which ones an agent gets to see."""

from __future__ import annotations

import json
import re

from assist.redact import PLACEHOLDER

SYSTEM = (
    "You improve a customer support reply. Return only a JSON array of at most 4 edits, each "
    '{"original": exact text copied from the reply, "replacement": better text, "reason": short}. '
    "Fix grammar, tone and unclear wording. Never add facts, numbers, links or promises."
)
_PROMISE = re.compile(r"\b(guarantee\w*|definitely|promise\w*|free of charge|refund you today|100%)", re.I)
_LINK = re.compile(r"(https?://|www\.)\S+|\S+@\S+\.\w+", re.I)


def parse(raw: str) -> list[dict]:
    start, end = raw.find("["), raw.rfind("]")
    # a reply that starts with a placeholder or prose still has to contain one JSON array
    while 0 <= start < end:
        try:
            data = json.loads(raw[start : end + 1])
            return [d for d in data if isinstance(d, dict)]
        except (json.JSONDecodeError, TypeError):
            start = raw.find("[", start + 1)
    return []


def reject_reason(text: str, original: str, replacement: str) -> str:
    if not original or original not in text:
        return "quotes text that is not in the reply"
    if original == replacement:
        return "changes nothing"
    if len(replacement) > 2 * len(original) + 40:
        return "rewrites far more than it quotes"
    if set(re.findall(r"\d+", replacement)) - set(re.findall(r"\d+", original)):
        return "adds a number the agent did not write"
    if sorted(PLACEHOLDER.findall(original)) != sorted(PLACEHOLDER.findall(replacement)):
        return "drops or invents a redacted value"
    if set(m.group() for m in _LINK.finditer(replacement)) - set(m.group() for m in _LINK.finditer(original)):
        return "adds a link or address"
    if _PROMISE.search(replacement) and not _PROMISE.search(original):
        return "adds a promise the agent did not make"
    return ""


def verify(redacted: str, proposals: list[dict]) -> tuple[list[dict], list[dict]]:
    accepted: list[dict] = []
    rejected: list[dict] = []
    for p in proposals[:6]:
        original, replacement = str(p.get("original", "")), str(p.get("replacement", ""))
        why = reject_reason(redacted, original, replacement)
        item = {"original": original, "replacement": replacement, "reason": str(p.get("reason", ""))[:120]}
        if not why and PLACEHOLDER.search(original):
            why = "touches redacted personal data"
        if why:
            rejected.append({**item, "rejected_because": why})
        else:
            accepted.append({**item, "kind": "model", "source": "model"})
    return accepted, rejected


def place(text: str, edits: list[dict], taken: list[dict]) -> list[dict]:
    """Maps edits found in the redacted text back to positions in what the agent typed."""
    placed: list[dict] = []
    for e in edits:
        start = text.find(e["original"])
        end = start + len(e["original"])
        if start >= 0 and not any(start < t["end"] and end > t["start"] for t in [*taken, *placed]):
            placed.append({**e, "start": start, "end": end})
    return placed
