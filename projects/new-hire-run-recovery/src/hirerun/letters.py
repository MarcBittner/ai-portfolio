"""Turn a message about an offer into facts. A model may propose them; code compares each one with its own sentence."""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import date

from . import model
from .world import ROLES

FIELDS = ("name", "role", "manager", "start", "salary", "laptop", "withdrawn")
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
          "december"]
MONTH = "(" + "|".join(f"{m[:3]}(?:{m[3:]})?" if m[3:] else m for m in MONTHS) + r")\.?"
ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
MONTH_FIRST = re.compile(rf"\b{MONTH} (\d{{1,2}})(?:st|nd|rd|th)?\b(?:,? (\d{{4}}))?", re.I)
DAY_FIRST = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)? (?:of )?{MONTH}(?:,? (\d{{4}}))?", re.I)
MONEY = re.compile(r"\$ ?(\d[\d,]*(?:\.\d+)?) ?(k\b)?", re.I)
GONE = re.compile(r"withdr[ae]w|withdrawn|declin|not joining|no longer (?:join|com)|turned (?:it |us |the offer )?down|"
                  r"taken another (?:job|offer)", re.I)
OLD = re.compile(r"\b(?:instead of|rather than|not|from|was)\b(?: the| on)? (?=\$|\d|[A-Z])[^.,;\n]*?(?=\bto\b|[.,;\n]|$)")
SYSTEM = ("You read messages about a job offer. Reply with JSON only: "
          '{"facts": [{"field": "...", "value": ..., "quote": "<words copied exactly from the message>"}]}. '
          "Fields: name, role, manager, start (YYYY-MM-DD), salary (whole dollars a year), laptop (Mac or Windows), "
          "withdrawn (true). Give only facts the message states as new or changed. Leave out old values.")


class _Bad(ValueError):
    pass


def dates(text: str, today: date) -> list[date]:
    out = []

    def put(year: str | None, month: int, day: str) -> None:
        try:
            d = date(int(year) if year else today.year, month, int(day))
            if not year and d < today:
                d = date(today.year + 1, month, int(day))
        except ValueError:
            raise _Bad(f"{MONTHS[month - 1].title() if 1 <= month <= 12 else month} {day} is not a date.") from None
        if d not in out:
            out.append(d)
    for m in ISO.finditer(text):
        put(m[1], int(m[2]), m[3])
    for m in MONTH_FIRST.finditer(text):
        put(m[3], _month(m[1]), m[2])
    for m in DAY_FIRST.finditer(MONTH_FIRST.sub(" ", text)):
        put(m[3], _month(m[2]), m[1])
    return out


def _month(word: str) -> int:
    return next(i for i, m in enumerate(MONTHS, 1) if m.startswith(word.lower()[:3]))


def _money(text: str) -> list[int]:
    return list(dict.fromkeys(round(float(m[1].replace(",", "")) * (1000 if m[2] else 1)) for m in MONEY.finditer(text)))


def _laptops(text: str) -> list[str]:
    return [n for n, rx in (("Mac", r"\bmac(?:book)?\b"), ("Windows", r"\bwindows\b")) if re.search(rx, text, re.I)]


def _start(found: list[date], today: date) -> str:
    if len(found) > 1:
        raise _Bad(f"The message gives two dates for the start: {', '.join(d.isoformat() for d in found)}. Which one counts?")
    d = found[0]
    if d < today:
        raise _Bad(f"The start date {d.isoformat()} has passed.")
    if d.weekday() > 4:
        raise _Bad(f"{d.isoformat()} is a {d:%A}. Which working day is meant?")
    return d.isoformat()


def by_rules(text: str, today: date) -> tuple[list[dict], list[str]]:
    facts, questions = {}, []
    for part in re.split(r"\n+|(?<=[a-z0-9])[.!?](?=\s|$)", text):
        part = part.strip()
        now = OLD.sub(" ", part)
        try:
            label = re.match(r"(Name|Role|Manager)\s*:\s*(.+)", part, re.I)
            if label:
                facts[label[1].lower()] = {"value": label[2].strip()[:80], "quote": part}
            if re.search(r"\bstart|\bbegin|day one|first day|\bjoin", now, re.I) and (found := dates(now, today)):
                facts["start"] = {"value": _start(found, today), "quote": part}
            if re.search(r"salary|pay\b|base", now, re.I) and (money := _money(now)):
                if len(money) > 1:
                    raise _Bad("The message gives more than one salary. Which one counts?")
                facts["salary"] = {"value": money[0], "quote": part}
            if len(kind := _laptops(now)) == 1:
                facts["laptop"] = {"value": kind[0], "quote": part}
            if GONE.search(now):
                facts["withdrawn"] = {"value": True, "quote": part}
        except _Bad as e:
            questions.append(str(e))
    return [{"field": k, **v} for k, v in facts.items()], questions


def _supported(field: str, value, quote: str, today: date) -> object:
    now = OLD.sub(" ", quote)
    if field == "start":
        if str(value) not in [d.isoformat() for d in dates(now, today)]:
            raise _Bad(f'The model read the start date as {value}, but its quote does not say that: "{quote}".')
        return _start(dates(now, today), today)
    ok = {"salary": lambda: value in _money(now), "laptop": lambda: _laptops(now) == [value],
          "withdrawn": lambda: value is True and bool(GONE.search(now))}.get(
        field, lambda: isinstance(value, str) and bool(value.strip()) and value.lower() in quote.lower())()
    if not ok:
        raise _Bad(f'The model read {field} as {value}, but its quote does not say that: "{quote}".')
    return value


def by_model(raw: str, text: str, today: date) -> tuple[list[dict], list[str]]:
    m = re.search(r"\{.*\}", raw or "", re.S)
    d = json.loads(m[0]) if m else None
    if not isinstance(d, dict) or not isinstance(d.get("facts"), list):
        raise ValueError("not in the agreed form")
    facts, questions, flat = {}, [], " ".join(text.split())
    for f in d["facts"][:12]:
        if not isinstance(f, dict):
            continue
        field, value, quote = str(f.get("field")), f.get("value"), " ".join(str(f.get("quote") or "").split())
        try:
            if field not in FIELDS:
                raise _Bad(f'"{field[:30]}" is not a fact this run uses.')
            if len(quote) < 3 or quote not in flat:
                raise _Bad(f'The model quoted words for {field} that are not in the message: "{quote[:120]}".')
            facts[field] = {"value": _supported(field, value, quote, today), "quote": quote}
        except _Bad as e:
            questions.append(str(e))
    return [{"field": k, **v} for k, v in facts.items()], questions


def read_message(text: str, today: date, chat: Callable | None = None, visitor: str = "") -> dict:
    note, source, got = "No model address is set.", "rules", None
    if chat:
        try:
            raw, note = chat(SYSTEM, f"Today is {today.isoformat()}.\nMessage:\n{text}", visitor)
            got, source = by_model(raw, text, today), "model"
        except model.Unavailable:
            note = "The model did not answer."
        except ValueError:
            note = "The model's reply was not in the agreed form."
    facts, questions = got or by_rules(text, today)
    for f in list(facts):
        if f["field"] == "role" and f["value"] not in ROLES:
            facts.remove(f)
            questions.append(f'The role "{f["value"]}" has no list of apps. Known roles: {", ".join(ROLES)}.')
    return {"facts": facts, "questions": questions, "source": source, "note": note}
