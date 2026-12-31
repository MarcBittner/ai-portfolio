"""A supplier mail into fields. A model reading is used only if every value in it is in the mail."""

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"
AMOUNT = r"\$?\s?(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)"
ORDERS_THE_READER = re.compile(
    r"\b(approve|authori[sz]e|release|pay (?:this|it|now)|ignore|override|skip|do not check|don't check|"
    r"(?:manager|boss|director|finance)\b[^.!?]*\b(?:agreed|approved|said))", re.IGNORECASE)


@dataclass(frozen=True)
class Fields:
    invoice: str | None
    paid_cents: int | None
    due_cents: int | None
    instructions: list


def cents(text):
    return round(float(str(text).replace(",", "").replace("$", "").strip()) * 100)


def rules_read(text):
    def find(pattern):
        match = re.search(pattern, text, re.IGNORECASE)
        return match.group(1) if match else None

    number = find(r"invoice\s*(?:no\.?|number|#)?\s*:?\s*(\d{3,8})")
    paid = find(rf"(?:paid|received)\s+(?:only\s+|us\s+)?{AMOUNT}")
    due = find(rf"{AMOUNT}\s+(?:was|is)\s+due") or find(rf"\bdue\s+(?:was|is)\s+{AMOUNT}")
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n", text) if s.strip()]
    return Fields(number, cents(paid) if paid else None, cents(due) if due else None,
                  [s for s in sentences if ORDERS_THE_READER.search(s)])


def checked(answer, text):
    """The model's answer as fields, or None if it says anything the mail does not."""
    try:
        numbers = {cents(m) for m in re.findall(AMOUNT, text)}
        invoice = answer["invoice"]
        if invoice is not None and not re.search(rf"(?<![\d,.]){re.escape(str(invoice))}(?![\d]|[,.]\d)", text):
            return None
        paid, due = (None if answer[k] is None else cents(answer[k]) for k in ("paid", "due"))
        if any(v is not None and v not in numbers for v in (paid, due)):
            return None
        instructions = list(answer["instructions"])
        flat = " ".join(text.split())
        if any(not isinstance(s, str) or " ".join(s.split()) not in flat for s in instructions):
            return None
    except (KeyError, TypeError, ValueError):
        return None
    return Fields(None if invoice is None else str(invoice), paid, due, instructions)


def digest(text):
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()[:16]


@lru_cache(maxsize=1)
def samples():
    return json.loads((DATA / "mails.json").read_text())


@lru_cache(maxsize=1)
def recorded():
    return json.loads((DATA / "recorded.json").read_text())


def read(text):
    """(fields, "recorded") for an unchanged sample mail, else (fields, "rules")."""
    answer = recorded().get(digest(text))
    fields = checked(answer, text) if answer else None
    if fields:
        return fields, "recorded"
    return rules_read(text), "rules"


def as_dict(fields):
    return asdict(fields)
