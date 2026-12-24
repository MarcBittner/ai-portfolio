"""One read of one call: seven facts, each yes carried by a line of the call."""
import re
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

Phrase = Annotated[str, Field(min_length=3, max_length=60)]
MAX_LINES, MAX_CHARS = 120, 12_000


class Fact(BaseModel):
    name: str = Field(max_length=40)
    by: Literal["agent", "caller"]
    question: str = Field(min_length=5, max_length=300)
    says: list[Phrase] = Field(min_length=1, max_length=15)
    unless: list[Phrase] = Field(default=[], max_length=15)

    @field_validator("says", "unless", mode="before")
    @classmethod
    def tidy(cls, value):
        return [p.strip() for p in value if not isinstance(p, str) or p.strip()] if isinstance(value, list) else value


class Line(BaseModel):
    who: Literal["agent", "caller"]
    text: str = Field(max_length=MAX_CHARS)


class Found(BaseModel):
    value: bool | None = None
    line: int | None = Field(default=None, ge=0, lt=MAX_LINES)
    quote: str = Field(default="", max_length=400)
    note: str = Field(default="", max_length=200)


class Read(BaseModel):
    by: Literal["phrases", "model"]
    facts: dict[str, Found] = Field(max_length=20)


class BadCall(ValueError):
    pass


DIGITS = re.compile(r"\d+(?:[ .–-]{1,3}\d+)*")


def _luhn(digits: str) -> bool:
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def hide_cards(text: str) -> str:
    return DIGITS.sub(lambda m: _without_card(m[0]), text)


def _without_card(run: str) -> str:
    """Looks at each stretch of whole digit groups, so an expiry date behind the number does not hide it."""
    groups = list(re.finditer(r"\d+", run))
    for i, first in enumerate(groups):
        digits, best = "", None
        for last in groups[i:]:
            digits += last[0]
            if len(digits) > 19:
                break
            if len(digits) >= 13 and _luhn(digits):
                best = last
        if best:
            return run[:first.start()] + "[card number removed]" + _without_card(run[best.end():])
    return run


def plain(text: str) -> str:
    return " ".join(text.replace("’", "'").replace("‘", "'").lower().split())


def lines_of(text: str) -> list[Line]:
    """Reads `Agent: ...` and `Caller: ...` lines. A line with no name goes on from the one before."""
    if len(text) > MAX_CHARS:
        raise BadCall(f"That call is over {MAX_CHARS:,} characters. Paste a shorter part of it.")
    out: list[Line] = []
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw:
            continue
        named = re.match(r"(?i)(agent|a|caller|customer|c)\s*:\s*(.*)$", raw)
        if named:
            out.append(Line(who="agent" if named[1].lower() in ("agent", "a") else "caller", text=named[2]))
        elif out:
            out[-1].text = f"{out[-1].text} {raw}"
        else:
            raise BadCall("Start each line with “Agent:” or “Caller:”.")
    if not out:
        raise BadCall("Paste a call first. Start each line with “Agent:” or “Caller:”.")
    if len(out) > MAX_LINES:
        raise BadCall(f"That call has over {MAX_LINES} lines. Paste a shorter part of it.")
    return [Line(who=x.who, text=hide_cards(x.text)) for x in out]


def by_phrases(lines: list[Line], facts: list[Fact]) -> Read:
    found = {}
    for f in facts:
        found[f.name] = Found(value=False)
        for i, line in enumerate(lines):
            text = plain(line.text)
            hit = next((p for p in f.says if plain(p) in text), None)
            if line.who == f.by and hit and not any(plain(p) in text for p in f.unless):
                found[f.name] = Found(value=True, line=i, quote=hit)
                break
    return Read(by="phrases", facts=found)


# A miss here means someone is contacted against their wish, so a model's no is checked against the phrases too.
DOUBLE_CHECKED = {"no_contact"}


def verified(read: Read, lines: list[Line], facts: list[Fact]) -> Read:
    """Keeps a model's yes only when its quote stands in the line it names, spoken by the right person."""
    phrases = by_phrases(lines, facts).facts
    out = {}
    for f in facts:
        got = read.facts.get(f.name)
        if got is None or got.value is None:
            out[f.name] = Found(note=got.note if got and got.note else "The model gave no answer.")
        elif got.value:
            line = lines[got.line] if got.line is not None and got.line < len(lines) else None
            if line is None or len(plain(got.quote)) < 3 or plain(got.quote) not in plain(line.text):
                out[f.name] = Found(note="The model said yes, but its quote is not in the call.")
            elif line.who != f.by:
                out[f.name] = Found(note=f"The model said yes, but the {f.by} did not say it.")
            else:
                out[f.name] = got.model_copy(update={"note": ""})
        elif f.name in DOUBLE_CHECKED and phrases[f.name].value:
            out[f.name] = phrases[f.name].model_copy(update={"value": None, "note": "The model said no, but this phrase says yes."})
        else:
            out[f.name] = Found(value=False)
    return Read(by=read.by, facts=out)
