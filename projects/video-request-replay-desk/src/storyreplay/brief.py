"""Reads what the person asked for, at the start and in each follow-up message. Plain code, no model."""
import re

from pydantic import BaseModel, ConfigDict, Field

LANGUAGES = ("English", "Spanish")
WORDS_PER_SECOND = 2.5
MAX_POINTS = 8


class Brief(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str = "the topic"
    seconds: int = 60
    language: str = "English"
    vertical: bool = False
    must: list[str] = Field(default_factory=list)
    never: list[str] = Field(default_factory=list)


def _items(text: str) -> list[str]:
    parts = re.split(r",|;|\band\b", text)
    return [p.strip(" .\"'").lower() for p in parts if 1 < len(p.strip(" .\"'")) <= 60]


def _seconds(text: str) -> int | None:
    found = re.search(r"\b(\d{1,4})[ -]?(seconds?|secs?|s\b|minutes?|mins?)", text, re.IGNORECASE)
    if not found:
        return None
    value = int(found[1]) * (60 if found[2].lower().startswith("m") else 1)
    return max(15, min(value, 300))


def _add(into: list[str], more: list[str]) -> list[str]:
    return (into + [m for m in more if m not in into])[:MAX_POINTS]


def read(message: str, brief: Brief | None = None) -> tuple[Brief, list[str]]:
    """Returns the brief after this message, and what the message changed."""
    old = brief or Brief()
    new = old.model_copy(deep=True)
    if brief is None:
        topic = re.search(r"\b(?:about|on|explaining|introducing)\s+([^.,;:\n]{3,60})", message, re.IGNORECASE)
        if topic:
            new.topic = topic[1].strip()
    if (seconds := _seconds(message)) is not None:
        new.seconds = seconds
    elif re.search(r"\bshorter\b", message, re.IGNORECASE):
        new.seconds = max(15, round(old.seconds * 0.6))
    elif re.search(r"\blonger\b", message, re.IGNORECASE):
        new.seconds = min(300, round(old.seconds * 1.5))
    for language in LANGUAGES:
        if re.search(rf"\b(?:in|to|into) {language}\b", message, re.IGNORECASE):
            new.language = language
    if re.search(r"\b(vertical|portrait|9:16)\b", message, re.IGNORECASE):
        new.vertical = True
    if re.search(r"\b(landscape|horizontal|16:9)\b", message, re.IGNORECASE):
        new.vertical = False
    never = r"\b(?:no|never mention|do not mention|don't mention|without|leave out|remove|drop)\s+([^.;\n]+)"
    for found in re.finditer(never, message, re.IGNORECASE):
        items = _items(found[1])
        new.never = _add(new.never, items)
        new.must = [m for m in new.must if m not in items]
    positive = re.sub(never, " ", message, flags=re.IGNORECASE)
    asked = r"\b(?:mention|cover|include|add a scene (?:about|on))\s+([^.;\n]+)"
    for found in re.finditer(asked, positive, flags=re.IGNORECASE):
        items = _items(found[1])
        new.must = _add(new.must, items)
        new.never = [n for n in new.never if n not in items]
    before, after = old.model_dump(), new.model_dump()
    return new, [k for k in after if after[k] != before[k]]
