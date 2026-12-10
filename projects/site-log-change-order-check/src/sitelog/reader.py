"""Reads the change order and the daily log. Rules first; the model only places entries that name no material."""

import re
from dataclasses import dataclass

from . import llm

MATERIALS = {
    "drywall": ("drywall", "sheetrock", "gyp board", "gypsum", "gwb"),
    "conduit": ("conduit", "emt"),
    "concrete": ("concrete",),
    "firestop": ("fire caulk", "firestop", "fire stop"),
    "rebar": ("rebar", "reinforcing steel"),
    "guardrail": ("guardrail", "guard rail"),
}

UNITS = {
    "sheet": ("sheets", "sheet", "boards", "board"),
    "lf": ("linear feet", "lin ft", "lf", "feet", "ft"),
    "cy": ("cubic yards", "cubic yard", "yards", "yard", "cy", "yds", "yd"),
    "each": ("each", "ea", "pieces", "pcs"),
}
UNIT_OF = {word: unit for unit, words in UNITS.items() for word in words}
QTY = re.compile(
    r"(?<![\w/.#])(\d[\d,]*(?:\.\d+)?)\s*(" + "|".join(sorted(map(re.escape, UNIT_OF), key=len, reverse=True)) + r")\b",
    re.I,
)
DELIVERY = re.compile(r"\b(delivered|delivery|received|dropped off|stocked)\b", re.I)
PLURAL = {"sheet": "sheets"}
MAX_LINES = 80
MAX_LINE = 240


class ParseError(ValueError):
    pass


@dataclass
class Item:
    line: int
    name: str
    qty: float
    unit: str
    cents: int
    material: str


@dataclass
class Entry:
    line: int
    kind: str  # work | delivery | note | duplicate | unit | no_qty | off_order | unread
    text: str
    item: int | None = None
    qty: float = 0
    unit: str = ""
    by: str = "rules"
    note: str = ""


def material_of(text: str) -> list[str]:
    low = text.lower()
    return [m for m, words in MATERIALS.items() if any(re.search(rf"\b{re.escape(w)}\b", low) for w in words)]


def _lines(text: str, what: str) -> list[str]:
    lines = text.replace("\r", "").strip().split("\n")
    if len(lines) > MAX_LINES or any(len(x) > MAX_LINE for x in lines):
        raise ParseError(f"the {what} is too long (at most {MAX_LINES} lines of {MAX_LINE} characters)")
    return lines


def change_order(text: str) -> list[Item]:
    items = []
    for n, raw in enumerate(_lines(text, "change order"), 1):
        if n == 1 and raw.upper().startswith("CHANGE ORDER"):
            continue
        if not raw.strip():
            continue
        parts = [p.strip() for p in raw.split("|")]
        m = re.fullmatch(r"(\d[\d,]{0,8}(?:\.\d+)?)\s*([A-Za-z ]+)", parts[1]) if len(parts) == 3 else None
        price = re.fullmatch(r"\$?(\d[\d,]{0,8}(?:\.\d{1,2})?)", parts[2]) if m else None
        if not price or m.group(2).strip().lower() not in UNIT_OF:
            raise ParseError(f"change order line {n}: expected 'item | quantity unit | unit price'")
        found = material_of(parts[0])
        items.append(
            Item(
                line=n,
                name=parts[0],
                qty=float(m.group(1).replace(",", "")),
                unit=UNIT_OF[m.group(2).strip().lower()],
                cents=round(float(price.group(1).replace(",", "")) * 100),
                material=found[0] if found else parts[0].split(",")[0].strip().lower(),
            )
        )
    if not items:
        raise ParseError("the change order has no item lines")
    return items


SYSTEM = (
    "You match a construction site log entry to a change order line. Crews use shorthand: boards are drywall, "
    "yards poured are concrete, pipe or sticks are conduit. Answer with the line number only, or the word none."
)
_REPLIES: dict[str, llm.Reply] = {}


def ask_model(text: str, candidates: list[Item], visitor: str = "") -> tuple[Item | None, str]:
    """The model may only pick one of the candidate line numbers or say none."""
    options = "\n".join(f"{c.line}: {c.name} (measured in {c.unit})" for c in candidates)
    prompt = f"Lines:\n{options}\n\nLog entry: {text}\n\nLine number:"
    reply = _REPLIES.get(prompt) or llm.chat(SYSTEM, prompt, max_tokens=6, visitor=visitor)
    if len(_REPLIES) < 500:
        _REPLIES[prompt] = reply
    source = f"{'the small CPU fallback' if reply.tier == 'fallback' else 'the free hosted'} model {reply.model}".strip()
    m = re.match(r"\W*(\d+|none)\b", reply.text.strip(), re.I)
    if not m:
        raise llm.Unavailable("model answer was not a line number")
    if m.group(1).lower() == "none":
        return None, source
    for c in candidates:
        if c.line == int(m.group(1)):
            return c, source
    raise llm.Unavailable("model picked a line that was not offered")


def daily_log(text: str, items: list[Item], use_model: bool = True, visitor: str = "") -> list[Entry]:
    entries: list[Entry] = []
    seen: dict[str, int] = {}
    model_calls = 0
    for n, raw in enumerate(_lines(text, "daily log"), 1):
        line = raw.strip()
        if not line:
            continue
        key = " ".join(line.lower().split())
        quantities = [(float(q.replace(",", "")), UNIT_OF[u.lower()]) for q, u in QTY.findall(line)]
        named = material_of(line)
        matched = [i for i in items if i.material in named or i.material in line.lower()]

        if DELIVERY.search(line):
            entries.append(Entry(n, "delivery", line, note="delivered, not installed: not counted"))
            continue
        if key in seen and quantities:
            entries.append(Entry(n, "duplicate", line, note=f"same entry as line {seen[key]}: counted once"))
            continue
        seen[key] = n

        if not quantities:
            if matched:
                entries.append(Entry(n, "no_qty", line, item=matched[0].line, note="names the material, gives no quantity"))
            else:
                entries.append(Entry(n, "note", line, note="no work quantity"))
            continue

        for qty, unit in quantities:
            fits = [i for i in matched if i.unit == unit]
            if fits:
                entries.append(Entry(n, "work", line, item=fits[0].line, qty=qty, unit=unit))
            elif matched:
                entries.append(
                    Entry(n, "unit", line, item=matched[0].line, qty=qty, unit=unit,
                          note=f"log says {unit}, change order measures {PLURAL.get(matched[0].unit, matched[0].unit)}")
                )
            elif named:
                entries.append(
                    Entry(n, "off_order", line, qty=qty, unit=unit, note=f"{named[0]} is not on this change order")
                )
            else:
                candidates = [i for i in items if i.unit == unit]
                if not candidates:
                    entries.append(Entry(n, "off_order", line, qty=qty, unit=unit, note=f"nothing is measured in {unit}"))
                    continue
                if not use_model or model_calls >= 4:
                    entries.append(Entry(n, "unread", line, qty=qty, unit=unit, note="names no material; model not asked"))
                    continue
                model_calls += 1
                try:
                    pick, source = ask_model(line, candidates, visitor)
                except llm.Unavailable as e:
                    entries.append(
                        Entry(n, "unread", line, qty=qty, unit=unit, note=f"names no material; model unavailable ({e})")
                    )
                    continue
                if pick:
                    entries.append(
                        Entry(n, "work", line, item=pick.line, qty=qty, unit=unit, by="model",
                              note=f"placed by {source}; quantity and unit read by code")
                    )
                else:
                    entries.append(
                        Entry(n, "unread", line, qty=qty, unit=unit, by="model",
                              note=f"{source} matched it to no line, so a person has to")
                    )
    return entries
