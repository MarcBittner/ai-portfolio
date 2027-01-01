"""Reads a request from its PDF: fixed forms by their places, free letters through a recorded model answer."""

import hashlib
import json
import re
from datetime import date
from pathlib import Path

import pdfplumber

from .forms import FIELDS, LAYOUTS

RECORDED = Path(__file__).with_name("recorded.json")

PROMPT = """You read a broker's letter that asks to add one truck to a company's insurance policy.
Reply with only one JSON object, no other text, with exactly these keys:
policy, company, vin, year, make, value, start_date.
Each key holds {{"value": ..., "quote": ...}}.
"quote" is the exact words copied from the letter that the value comes from.
"value" is: policy, company, vin and make as strings; year and value as integers (value in US dollars,
the figure the truck is to be insured for); start_date as YYYY-MM-DD, the day cover should begin.
If the letter does not state something, or you cannot tell which is meant, give null for value and quote.
Do not guess. Copy the vehicle number exactly as written, even if it looks wrong.

Letter:
<<<
{letter}
>>>"""


def _lines(page) -> list[dict]:
    return page.extract_words(keep_blank_chars=True, x_tolerance=1.5)


def _at(words: list[dict], x: float, top: float, width: float) -> str:
    return " ".join(w["text"] for w in words if x - 2 <= w["x0"] <= x + width and abs(w["top"] - top) < 4).strip()


def _typed(field: str, text: str):
    if not text:
        return None
    if field == "value":
        digits = re.sub(r"[$,\s]", "", text)
        return int(digits) if digits.isdigit() else None
    if field == "year":
        return int(text) if text.isdigit() else None
    if field == "start_date":
        found = re.fullmatch(r"(\d\d)/(\d\d)/(\d{4})", text)
        try:
            return date(int(found[3]), int(found[1]), int(found[2])).isoformat() if found else None
        except ValueError:
            return None
    return text


def _box(word: dict) -> list[float]:
    return [round(word[k], 1) for k in ("x0", "top", "x1", "bottom")]


def read_form(path: Path, broker: str) -> dict:
    """Reads by the known places of this broker's form. It does not know when a broker changes the form."""
    layout = LAYOUTS[broker]
    with pdfplumber.open(path) as pdf:
        words = _lines(pdf.pages[0])
    values, places = {}, {}
    for field in FIELDS:
        _, _, _, x, top, width = layout[field]
        values[field] = _typed(field, _at(words, x, top, width))
        places[field] = [x - 3, top - 3, x + 150, top + 13]
    found = sum(_at(words, lx, ly, 20) == label for label, lx, ly, *_ in layout.values())
    return {"values": values, "places": places, "likeness": found / len(layout), "unproven": [],
            "reader": "form", "words": _words(words)}


def _words(words: list[dict]) -> list[list]:
    return [[w["text"], *_box(w)] for w in words]


def letter_text(path: Path) -> tuple[str, list[dict]]:
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[0]
        return page.extract_text(), _lines(page)


def prompt_for(text: str) -> str:
    return PROMPT.format(letter=text)


def key_of(prompt: str) -> str:
    return hashlib.sha256(prompt.encode()).hexdigest()[:16]


def load_recorded() -> dict:
    return json.loads(RECORDED.read_text()) if RECORDED.exists() else {}


def _flat(text: str) -> str:
    return " ".join(str(text).split()).casefold()


def _proven(field: str, value, quote: str) -> bool:
    """Whether the quoted words hold the value. A start date may be worked out from words such as 'today'."""
    if field == "start_date":
        return True
    if field in ("value", "year"):
        return str(value) in re.sub(r"[$,]", "", quote)
    return _flat(value) in _flat(quote)


def check_answer(text: str, answer: str) -> tuple[dict, dict, list[str]]:
    """Code's check of what the model said: every value needs words that really stand in the letter."""
    values, quotes, unproven = dict.fromkeys(FIELDS), {}, []
    try:
        found = re.search(r"\{.*\}", answer, re.S)
        data = json.loads(found[0])
    except (TypeError, ValueError):
        return values, quotes, list(FIELDS)
    for field in FIELDS:
        entry = data.get(field) if isinstance(data, dict) else None
        if not isinstance(entry, dict) or entry.get("value") is None:
            continue
        value, quote = entry["value"], str(entry.get("quote") or "")
        try:
            if field in ("value", "year"):
                value = int(value)
            elif field == "start_date":
                value = date.fromisoformat(value).isoformat()
            else:
                value = str(value).strip()
        except (TypeError, ValueError):
            unproven.append(field)
            continue
        values[field] = value
        quotes[field] = quote
        if not quote or _flat(quote) not in _flat(text) or not _proven(field, value, quote):
            unproven.append(field)
    return values, quotes, unproven


def _find(words: list[dict], quote: str) -> list[float] | None:
    """The box around the lines of the letter that hold the quote."""
    joined, spans = "", []
    for w in words:
        start = len(joined) + bool(joined)
        joined = f"{joined} {_flat(w['text'])}".strip()
        spans.append((start, len(joined), w))
    at = joined.find(_flat(quote))
    if at < 0 or not quote:
        return None
    hit = [w for start, end, w in spans if end > at and start < at + len(_flat(quote))]
    return [min(w["x0"] for w in hit) - 3, min(w["top"] for w in hit) - 3,
            max(w["x1"] for w in hit) + 3, max(w["bottom"] for w in hit) + 3]


def read_letter(path: Path, recorded: dict) -> dict:
    text, words = letter_text(path)
    entry = recorded.get(key_of(prompt_for(text)))
    values, quotes, unproven = check_answer(text, entry["answer"] if entry else "")
    places = {f: box for f, q in quotes.items() if (box := _find(words, q))}
    return {"values": values, "places": places, "likeness": None, "unproven": unproven,
            "reader": "letter", "words": _words(words)}


def read_request(item: dict, folder: Path, recorded: dict) -> dict:
    path = folder / f"{item['id']}.pdf"
    if item["layout"] == "letter":
        return read_letter(path, recorded)
    return read_form(path, item["broker"])
