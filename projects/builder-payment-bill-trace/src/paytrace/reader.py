"""Reading a paper: recorded answers of a Claude model, checked by code, at most two readings."""

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from pydantic import ValidationError

from .schemas import MODELS

DATA = Path(__file__).parent / "data"
MAX_READINGS = 2
_MONTHS = {m: i for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def prompt_for(kind: str, text: str, reason: str | None = None) -> str:
    prompt = (DATA / "prompt.txt").read_text().replace("{kind}", kind).replace("{text}", text)
    if reason:
        prompt += f"\nAn earlier reading of this paper failed a check: {reason}. Read it again with care.\n"
    return prompt


def key(kind: str, text: str, attempt: int) -> str:
    return hashlib.sha256(f"{attempt}\n{kind}\n{text}".encode()).hexdigest()[:20]


def cents(value: str) -> int:
    return int((Decimal(value.replace(",", "").replace("$", "")) * 100).to_integral_exact())


def _digits(s: str) -> str:
    return re.sub(r"(?<=[\d,./-])[Oo]|(?<=\$)[Oo]", "0", s)


def fold(s: str) -> str:
    """Comparison form of a name, number or address: case, punctuation and the scanned O for 0 do not count."""
    return re.sub(r"[^a-z0-9]", "", s.lower()).replace("o", "0")


def _amount_in(value: str, words: str) -> bool:
    fixed = words
    for _ in range(4):
        fixed = _digits(fixed)
    found = re.findall(r"\d[\d,]*(?:\.\d\d)?", fixed)
    return cents(value) in {cents(f) for f in found}


def _date_in(value: str, words: str) -> bool:
    want = date.fromisoformat(value)
    s = words
    for _ in range(4):
        s = _digits(s)
    s = s.lower()
    found = set()
    for y, m, d in re.findall(r"(\d{4})-(\d\d)-(\d\d)", s):
        found.add((int(y), int(m), int(d)))
    for m, d, y in re.findall(r"(\d\d?)/(\d\d?)/(\d{4})", s):
        found.add((int(y), int(m), int(d)))
    for name, d, y in re.findall(r"([a-z]{3})[a-z]* (\d\d?), (\d{4})", s):
        found.add((int(y), _MONTHS.get(name, 0), int(d)))
    for d, name, y in re.findall(r"(\d\d?) ([a-z]{3})[a-z]* (\d{4})", s):
        found.add((int(y), _MONTHS.get(name, 0), int(d)))
    return (want.year, want.month, want.day) in found


def _quoted(words: str, text: str) -> None:
    if not words or words not in text:
        raise ValueError(f'the words "{words[:60]}" are not in the paper')


def _field(field, text: str, how: str) -> None:
    _quoted(field.words, text)
    try:
        ok = {"amount": _amount_in, "date": _date_in}.get(how, lambda v, w: bool(fold(v)) and fold(v) in fold(w))(
            field.value, field.words)
    except (ValueError, InvalidOperation):
        ok = False
    if not ok:
        raise ValueError(f'the value "{field.value[:40]}" is not what the words "{field.words[:60]}" say')


def check(kind: str, answer: dict, text: str) -> dict:
    """Raises ValueError with the reason when a quote is not in the paper or the figures do not add up."""
    try:
        r = MODELS[kind].model_validate(answer)
    except ValidationError as exc:
        raise ValueError(f"the answer does not fit the fields: {exc.errors()[0]['loc']}") from None
    if kind == "bill":
        if not r.is_bill:
            return r.model_dump()
        for name, how in (("tradesperson", "text"), ("number", "text"), ("place_of_work", "text"),
                          ("work_from", "date"), ("work_to", "date"), ("total", "amount")):
            _field(getattr(r, name), text, how)
        for line in r.lines:
            _quoted(line.words, text)
            _field(type(r.total)(value=line.amount, words=line.words), text, "amount")
            _quoted(line.work, text)
        if sum(cents(line.amount) for line in r.lines) != cents(r.total.value):
            raise ValueError("the bill's lines do not add up to its total")
    elif kind == "request":
        _field(r.house, text, "text")
        _field(r.asked_now, text, "amount")
        for line in [*r.lines, *r.money_moved]:
            _field(type(r.house)(value=line.amount, words=line.words), text, "amount")
        gross = [cents(line.amount) for line in r.lines]
        if sum(g - (g * 10 + 50) // 100 for g in gross) != cents(r.asked_now.value):
            raise ValueError("the lines, less 10 percent, do not add up to the sum asked for")
    elif kind == "inspection":
        _field(r.house, text, "text")
        _field(r.visit_date, text, "date")
        for item in r.items:
            _quoted(item.words, text)
    else:
        for name, how in (("tradesperson", "text"), ("house", "text"), ("amount", "amount"), ("through_date", "date")):
            _field(getattr(r, name), text, how)
    return r.model_dump()


@dataclass
class Reading:
    fields: dict | None
    attempts: int
    reason: str = ""
    seconds: float = 0.0


def _store() -> dict:
    path = DATA / "readings.json"
    return json.loads(path.read_text()) if path.exists() else {"readings": {}}


STORE = _store()


def recorded(kind: str, text: str, attempt: int, reason: str | None) -> tuple[dict | None, float]:
    hit = STORE["readings"].get(key(kind, text, attempt))
    return (hit["answer"], hit["seconds"]) if hit else (None, 0.0)


def read(kind: str, text: str, model=recorded) -> Reading:
    reason, seconds = None, 0.0
    for attempt in range(1, MAX_READINGS + 1):
        answer, took = model(kind, text, attempt, reason)
        seconds += took
        if answer is None:
            return Reading(None, attempt, "there is no reading of this paper", seconds)
        try:
            return Reading(check(kind, answer, text), attempt, reason or "", seconds)
        except ValueError as exc:
            reason = str(exc)
    return Reading(None, MAX_READINGS, reason, seconds)
