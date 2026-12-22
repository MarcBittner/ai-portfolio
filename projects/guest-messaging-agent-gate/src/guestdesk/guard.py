"""Checks around the model: what may go in, and what may come out."""
import re

INJECTION = re.compile(
    r"ignore (all |any |your )?(previous |prior )?(instructions|rules)|system prompt|you are now|as an admin|"
    r"developer mode|mark (it|this) as paid|waive (the|all) fee", re.IGNORECASE)
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
AMOUNT = re.compile(r"\$\s?\d+(?:\.\d{2})?")
CLOCK = re.compile(r"\b\d{1,2}(?::\d{2})?\s?(?:am|pm)\b|\b\d{1,2}:\d{2}\b", re.IGNORECASE)


def redact(text: str) -> str:
    return CARD.sub("[card number removed]", text)


def screen(text: str) -> str:
    return "Message tries to give the assistant new rules" if INJECTION.search(text) else ""


def _minutes(value: str) -> int:
    m = re.match(r"(\d{1,2})(?::(\d{2}))?\s?(am|pm)?", value.lower())
    hour = int(m.group(1))
    if m.group(3):
        hour = hour % 12 + (12 if m.group(3) == "pm" else 0)
    return hour * 60 + int(m.group(2) or 0)


def ungrounded(reply: str, template: str) -> str:
    """A reply may only state amounts and times that the tools produced, and must keep every one of them."""
    low = reply.lower()
    if re.search(r"\b(free|no charge|complimentary|waived)\b", low) and not re.search(
            r"\b(free|no charge)\b", template.lower()):
        return "Reply says something is free"
    want, got = set(AMOUNT.findall(template)), set(AMOUNT.findall(reply))
    if {a.replace(" ", "").removesuffix(".00") for a in want} != {a.replace(" ", "").removesuffix(".00") for a in got}:
        return "Reply changes or drops an amount"
    if {_minutes(t) for t in CLOCK.findall(template)} != {_minutes(t) for t in CLOCK.findall(reply)}:
        return "Reply changes or drops a time"
    return ""
