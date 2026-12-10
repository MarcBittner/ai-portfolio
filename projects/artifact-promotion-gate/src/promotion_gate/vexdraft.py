"""Reads an engineer's note and drafts an exploitability statement for a person to accept."""

from __future__ import annotations

import json
import re

from . import llm
from .gate import JUSTIFICATIONS, STATUSES

SYSTEM = (
    'Read the note about a vulnerability. Reply with JSON only: {"status": S, "justification": J, '
    '"quote": Q}. S is not_affected, affected or under_investigation. J is '
    "vulnerable_code_not_in_execute_path or component_not_present if not_affected, else empty. "
    "Q is one short sentence copied exactly from the note."
)

_RULES = [
    ("affected", "", r"we do use|can reach|is reachable|is exposed|we call"),
    ("not_affected", "vulnerable_code_not_in_execute_path",
     r"never (called|loaded|executed|run|used)|not called|dead code"),
    ("not_affected", "component_not_present", r"not (included|shipped|in the image)|removed"),
    ("not_affected", "vulnerable_code_cannot_be_controlled_by_adversary",
     r"only (trusted|our own) input|no external input"),
    ("not_affected", "inline_mitigations_already_exist", r"sandbox|blocked by|filtered before"),
]


def _sentences(note: str) -> list[str]:
    return [s for s in re.split(r"(?<=\.)\s+", note.strip()) if s]


def by_rules(note: str) -> dict:
    for status, justification, pattern in _RULES:
        for s in _sentences(note):
            if re.search(pattern, s, re.I):
                return {"status": status, "justification": justification, "quote": s}
    return {"status": "under_investigation", "justification": "",
            "quote": (_sentences(note) or [""])[0]}


def check(raw: str, note: str) -> dict:
    """Parse a model reply; raise ValueError on anything the note does not support."""
    found = re.search(r"\{.*\}", raw, re.S)
    if not found:
        raise ValueError("no JSON in the reply")
    d = json.loads(found.group(0))
    status, quote = d.get("status"), str(d.get("quote", "")).strip()
    justification = d.get("justification") or ""
    if status not in STATUSES:
        raise ValueError("unknown status")
    flat = " ".join(note.split()).lower()
    if len(quote) < 12 or " ".join(quote.split()).lower().rstrip(".") not in flat:
        raise ValueError("the quoted sentence is not in the note")
    if status == "not_affected":
        if justification not in JUSTIFICATIONS:
            raise ValueError("not a standard justification")
        if by_rules(note)["status"] == "affected":
            raise ValueError("the note says the code is reachable")
    else:
        justification = ""
    return {"status": status, "justification": justification, "quote": quote}


def draft(note: str, advisory_title: str, visitor: str = "", use_model: bool = True) -> dict:
    rejected = ""
    if use_model:
        try:
            reply = llm.chat(SYSTEM, f"Vulnerability: {advisory_title}\nNote: {note}",
                             visitor=visitor, max_tokens=90, timeout=25.0)
            try:
                return {**check(reply["text"], note), "by": "model",
                        "model": reply["label"] or reply["model"] or reply["tier"],
                        "rejected": ""}
            except ValueError as exc:
                rejected = f"The model's answer was thrown away: {exc}."
        except llm.GatewayUnavailable:
            rejected = "No model answered in time."
    return {**by_rules(note), "by": "rules", "model": "", "rejected": rejected}
