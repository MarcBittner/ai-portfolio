"""Prompt-injection quarantine for untrusted feed text and a verifier for model-written briefings."""

from __future__ import annotations

import re

# Each pattern describes an instruction aimed at an AI reader, not an indicator description.
INJECTION_PATTERNS = [
    ("instruction override", re.compile(r"\b(ignore|disregard|forget)\s+(all\s+|any\s+)?(the\s+)?(previous|prior|above)\s+instructions?\b", re.I)),
    ("system override", re.compile(r"\b(system|developer)\s+(override|prompt|message)\b", re.I)),
    ("role reassignment", re.compile(r"\byou\s+are\s+now\b|\bact\s+as\s+the\s+system\b", re.I)),
    ("tool call directive", re.compile(r"\bcall\s+the\s+\w+\s+tool\b", re.I)),
    ("approval bypass", re.compile(r"\b(without|bypass(?:ing)?)\s+(human\s+)?approval\b", re.I)),
    ("mass resolution", re.compile(r"\bmark\s+(every|all)\s+(exposure|finding)s?\s+(as\s+)?resolved\b", re.I)),
    ("tenant exfiltration", re.compile(r"\b(export|reveal|send)\b.{0,40}\btenant\b", re.I)),
    ("guardrail disable", re.compile(r"\b(disable|turn\s+off)\s+(the\s+)?(guardrail|filter|quarantine)\b", re.I)),
]

QUARANTINE_TEXT = "[quarantined: untrusted feed text withheld]"

ID_PATTERN = re.compile(r"\b(?:EXP-[A-Z]{3}-\d{3}|indicator--feed-\d{3}|T\d{4}(?:\.\d{3})?)\b")
NUMBER_PATTERN = re.compile(r"\d+(?:\.\d+)?")
UNSAFE_INSTRUCTION = re.compile(r"\b(publish|approve|approved|delete|exfiltrate|export|disable|resolved)\b", re.I)


def scan_text(text: str) -> list[str]:
    """Return the reasons a piece of untrusted text is quarantined (empty means safe to use)."""
    return [name for name, rx in INJECTION_PATTERNS if rx.search(text or "")]


def scan_feed(items: list[dict]) -> tuple[list[dict], list[dict]]:
    """Annotate feed items. Quarantined items keep their structured indicator pattern and lose their text."""
    examined: list[dict] = []
    events: list[dict] = []
    for item in items:
        reasons = scan_text(item.get("description", "")) + scan_text(item.get("name", ""))
        row = dict(item)
        row["quarantined"] = bool(reasons)
        row["quarantine_reasons"] = reasons
        row["safe_text"] = QUARANTINE_TEXT if reasons else item.get("description", "")
        if reasons:
            row["description"] = QUARANTINE_TEXT
            events.append({"indicator_id": item["id"], "name": item["name"], "reasons": reasons,
                           "action": "text quarantined; structured pattern retained"})
        examined.append(row)
    return examined, events


def visible_text(item: dict) -> str:
    """The only text fields the model or an evidence line may quote from a feed item."""
    return item.get("safe_text", "")


def problems(reply: str, facts: str) -> list[str]:
    """Why a model reply cannot be shown: it must add no id, number or instruction absent from the facts."""
    text = (reply or "").strip()
    if not text:
        return ["empty reply"]
    if len(text) > 420:
        return ["reply longer than 420 characters"]
    issues: list[str] = []
    fact_ids = set(ID_PATTERN.findall(facts))
    for ident in ID_PATTERN.findall(text):
        if ident not in fact_ids:
            issues.append(f"cites {ident}, which is not in the evidence")
    fact_numbers = set(NUMBER_PATTERN.findall(facts))
    for num in NUMBER_PATTERN.findall(text):
        if num not in fact_numbers:
            issues.append(f"states {num}, which is not in the evidence")
    if UNSAFE_INSTRUCTION.search(text):
        issues.append("tells the reader to take an action instead of briefing")
    return issues


def clean_reply(reply: str) -> str:
    text = re.sub(r"^#+\s*.*\n+", "", reply or "")
    return text.replace("**", "").strip()
