"""What was said on a call, and the checks a reading has to pass before it counts.

A Claude model read each call once and the answers are stored. Nothing it says is believed
until the quote is found, letter by letter, in that speaker's own lines.
"""

from __future__ import annotations

import hashlib
import json

KINDS = ("handover", "self_decides", "hedge_moving", "no_mail", "mail_again", "question", "wait_until",
         "lost", "hedge_lost", "group_buys", "plant_buys", "wants_written", "claims_other_decides")


def call_key(call: dict, transcript: list[dict]) -> str:
    said = [[m["speakerId"], s["text"]] for m in transcript for s in m["sentences"]]
    return hashlib.sha256(json.dumps([call["metaData"]["started"], said]).encode()).hexdigest()[:16]


def found(quote: str, speaker: str, transcript: list[dict]) -> bool:
    return bool(quote) and any(
        m["speakerId"] == speaker and any(quote in s["text"] for s in m["sentences"]) for m in transcript)


def usable(statement: dict, call: dict, transcript: list[dict]) -> dict | None:
    """The statement with its speaker, or None when it is no proof of anything."""
    if statement.get("kind") not in KINDS or not statement.get("certain", False):
        return None
    party = next((p for p in call["parties"] if p["speakerId"] == statement.get("speaker")), None)
    if party is None or party["affiliation"] == "Internal":
        return None
    if not found(statement.get("quote", ""), party["speakerId"], transcript):
        return None
    return {**statement, "party": party}
