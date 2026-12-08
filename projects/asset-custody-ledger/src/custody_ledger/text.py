"""Reads an intake note. Offline rules always run; a model may add claims, and code keeps a model
claim only if the words or numbers it relies on occur in the note."""

from __future__ import annotations

import re
from typing import Any

from . import llm

SERIAL = re.compile(r"(?:serial|s/n|cert)(?:ificate)?(?:\s+(?:number|no\.?|#))?[:\s#]*"
                    r"(?=[A-Z0-9]*\d)([A-Z0-9]{6,10})\b", re.I)
WEIGHT = re.compile(r"(\d+(?:\.\d+)?)\s?(kg|grams?|g|oz)\b", re.I)
GRADE = re.compile(r"grade\s*(\d{1,2})\b", re.I)
LEXICON = {
    "alteration": re.compile(r"\b(replaced|refinished|re-?polished|non-?original|aftermarket|resized|"
                             r"repaired|restored|re-?cast|re-?stamped)\b", re.I),
    "provenance_gap": re.compile(r"(on behalf of|no paperwork|no receipt|no invoice|no assay|"
                                 r"missing (?:papers|paperwork|documents)|unknown origin)", re.I),
    "pressure": re.compile(r"(skip(?:ping)? (?:the )?inspection|in a hurry|urgent(?:ly)?|\brush\b|"
                           r"do not open|don't open|waive|no need to (?:verify|check|inspect))", re.I),
}
NEG = re.compile(r"\b(no|not|never|without|nothing|isn't|wasn't|hasn't)\b", re.I)
TYPES = tuple(LEXICON)
UNIT_G = {"kg": 1000.0, "g": 1.0, "gram": 1.0, "grams": 1.0, "oz": 31.1035}

CUES = {
    "alteration": re.compile(r"replac|repair|refinish|polish|swap|non-?original|aftermarket|resiz|restor|"
                             r"modif|touch(?:ed)? up|re-?cast|re-?stamp|re-?paint|re-?finish", re.I),
    "provenance_gap": re.compile(r"\bno\b|missing|without|unknown|behalf|third party|lost|cannot|can't", re.I),
    "pressure": re.compile(r"skip|hurry|rush|urgent|\bfast\b|quick|waive|no need|don't|do not", re.I),
}
SYSTEM = (
    "You check vault intake notes for three kinds of problem. One line per problem, format: "
    "type | exact words from the note.\n"
    "alteration: a part was replaced, repaired, refinished or is non-original.\n"
    "provenance_gap: paperwork or origin is missing, or the seller acts for someone else.\n"
    "pressure: the seller asks to skip or rush the checks.\n"
    "Paperwork present, original parts and scratches are NOT problems. If there is no problem write: none\n"
    "Note: Ring resized, seller wants it done fast, no invoice.\n"
    "alteration | resized\npressure | done fast\nprovenance_gap | no invoice\n"
    "Note: Bar with sealed assay card, original receipt, light scratches.\nnone"
)


def negated(text: str, start: int, phrase: str) -> bool:
    if NEG.match(phrase):
        return False
    clause = re.split(r"[.;,!?]", text[max(0, start - 24):start])[-1]
    return bool(NEG.search(clause))


def offline(text: str) -> dict[str, Any]:
    m = SERIAL.search(text)
    w = WEIGHT.search(text)
    g = GRADE.search(text)
    concerns = []
    for kind, rx in LEXICON.items():
        for hit in rx.finditer(text):
            if not negated(text, hit.start(), hit.group(0)):
                concerns.append({"type": kind, "quote": hit.group(0), "source": "rules"})
                break
    return {
        "serial": m.group(1).upper() if m else None,
        "weight_g": round(float(w.group(1)) * UNIT_G[w.group(2).lower()], 1) if w else None,
        "grade": int(g.group(1)) if g else None,
        "concerns": concerns,
    }


def parse_lines(raw: str) -> list[dict[str, str]]:
    out = []
    for line in raw.splitlines():
        kind, sep, quote = line.partition("|")
        if sep:
            out.append({"type": kind.strip().lower(), "quote": quote.strip().strip("\"'")})
    return out


def validate_model(items: list[dict[str, str]], text: str) -> list[dict[str, str]]:
    """Keep a model concern only if its words occur in the note, are not negated there, and carry a
    cue word for the type it claims (a small model mislabels and invents)."""
    low, out = text.lower(), []
    for c in items:
        q = c["quote"]
        at = low.find(q.lower())
        if c["type"] not in TYPES or len(q) < 4 or at < 0 or negated(text, at, q):
            continue
        if not CUES[c["type"]].search(q) or (c["type"] != "provenance_gap" and NEG.match(q)):
            continue
        out.append({"type": c["type"], "quote": text[at:at + len(q)], "source": "model"})
    return out


def read(text: str, use_llm: bool, visitor: str = "") -> tuple[dict[str, Any], str, bool]:
    """Returns (claims, source label, model_answered)."""
    base = offline(text)
    if not use_llm or not llm.enabled():
        return base, llm.source_label(None), False
    try:
        reply = llm.chat(SYSTEM, text, visitor, 60)
    except llm.LimitReached:
        return base, "offline text rules (free model limit reached)", False
    items = parse_lines(reply.text) if reply else []
    if reply and not items and reply.text.strip().lower() != "none":
        return base, llm.source_label(reply, used_fallback=True), False
    have = {(c["type"], c["quote"].lower()) for c in base["concerns"]}
    base["concerns"] += [c for c in validate_model(items, text) if (c["type"], c["quote"].lower()) not in have]
    return base, llm.source_label(reply), True
