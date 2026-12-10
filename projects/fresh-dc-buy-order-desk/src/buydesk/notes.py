"""Turns a buyer's note into one proposed forecast change.

The model only reads the sentence. Code keeps its answer only if the product and the number are
really in the note and in range; otherwise a rules parser answers.
"""

import json
import re

from . import llm
from .data import BY_SKU, ITEMS

KINDS = {"demand_pct": (-80, 200), "delay_days": (1, 7), "on_hand": (0, 5000)}
SYSTEM = (
    "Read a produce buyer's note. Reply with JSON only: "
    '{"sku": "BANA", "kind": "delay_days", "value": 1}. '
    'kind is "demand_pct", "delay_days" or "on_hand". value is an integer. '
    "demand_pct is negative when demand falls. delay_days is how late a delivery is. "
    "on_hand is a fresh count of cases. If the note is none of these reply {}. Codes: "
    + ", ".join(f"{i.sku}={i.words[0]}" for i in ITEMS)
)
WORDS = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
UP = r"\b(up|more|higher|increase|spike|jump|rise|surge)"
DOWN = r"\b(down|less|lower|drop|fall|fell|decrease|slow|soft)"


class Rejected(Exception):
    pass


def mentioned(note: str) -> list[str]:
    low = note.lower()
    return [i.sku for i in ITEMS if any(re.search(rf"\b{w}\b", low) for w in i.words)]


def numbers(note: str) -> set[int]:
    low = note.lower()
    found = {int(n) for n in re.findall(r"\d+", low)}
    return found | {v for w, v in WORDS.items() if re.search(rf"\b{w}\s+days?\b", low)}


def check(raw: dict, note: str, off: frozenset[str] = frozenset()) -> dict:
    sku, kind, value = raw.get("sku"), raw.get("kind"), raw.get("value")
    if sku not in BY_SKU or kind not in KINDS or type(value) is not int:
        raise Rejected("not one change to one product")
    if "grounding" not in off:
        if mentioned(note) != [sku]:
            raise Rejected("the note does not name exactly that product")
        if abs(value) not in numbers(note):
            raise Rejected("that number is not in the note")
    lo, hi = KINDS[kind]
    if not lo <= value <= hi:
        raise Rejected(f"{value} is outside the allowed range {lo} to {hi}")
    return {"sku": sku, "kind": kind, "value": value}


def rules(note: str) -> dict:
    low = note.lower()
    skus = mentioned(note)
    if len(skus) != 1:
        return {}
    pct = re.search(r"(\d+)\s*(%|percent)", low)
    if pct:
        n = int(pct.group(1))
        if re.search(DOWN, low):
            return {"sku": skus[0], "kind": "demand_pct", "value": -n}
        if re.search(UP, low):
            return {"sku": skus[0], "kind": "demand_pct", "value": n}
        return {}
    late = re.search(r"\b(\d+|a|one|two|three|four|five)\s+days?\s+(late|behind)", low)
    if late:
        g = late.group(1)
        return {"sku": skus[0], "kind": "delay_days", "value": WORDS.get(g) or int(g)}
    count = re.search(r"\bcount(?:ed)?\b\D{0,40}?(\d+)\s*cases", low)
    if count:
        return {"sku": skus[0], "kind": "on_hand", "value": int(count.group(1))}
    return {}


def parse(text: str) -> dict:
    m = re.search(r"\{[^{}]*\}", text)
    if not m:
        return {}
    # small models often leave the product code unquoted
    return json.loads(re.sub(r'("sku"\s*:\s*)([A-Z]+)', r'\1"\2"', m.group(0)))


def read(note: str, use_model: bool, visitor: str = "") -> dict:
    why = ""
    if use_model:
        try:
            reply = llm.chat(SYSTEM, note, max_tokens=40, visitor=visitor)
            change = check(parse(reply.text), note)
            return {**change, "read_by": reply.source, "model_note": ""}
        except llm.Unavailable as e:
            why = f"model unavailable ({e}); rules parser used"
        except (Rejected, ValueError) as e:
            why = f"model answer refused ({e}); rules parser used"
    return {**check(rules(note), note), "read_by": "rules parser", "model_note": why}
