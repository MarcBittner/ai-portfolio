"""Reads what a visitor sends: customers, open visits and past answers as CSV. Every refusal names the line."""
import csv
import io
import re
from pathlib import Path

SAMPLE = Path(__file__).parent / "sample"
MAX_ROWS = {"customers": 3000, "visits": 200, "history": 60}
COLUMNS = {
    "customers": ["id", "name", "trade", "reason", "value_usd", "days_waiting", "last_texted_days", "opted_out", "open_complaint", "next_visit"],
    "visits": ["visit", "day", "window", "trade", "technician"],
    "history": ["trade", "reason", "texts", "yes"],
}
KEYS = {"customers": ("id",), "visits": ("visit",), "history": ("trade", "reason")}
MAY_BE_EMPTY = {"last_texted_days", "next_visit", "technician"}
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


class InputError(ValueError):
    pass


def sample() -> dict:
    return {t: (SAMPLE / f"{t}.csv").read_text() for t in COLUMNS}


def _whole(text: str) -> int:
    if not re.fullmatch(r"[0-9]{1,6}", text):
        raise ValueError(f'"{text[:40]}" is not a whole number from 0 to 999999')
    return int(text)


def _yes_no(text: str) -> bool:
    if text.lower() not in ("yes", "no"):
        raise ValueError(f'"{text[:40]}" should be yes or no')
    return text.lower() == "yes"


def _day(text: str) -> str:
    if text.capitalize()[:3] not in DAYS:
        raise ValueError(f'"{text[:40]}" should be a day such as Tue')
    return text.capitalize()[:3]


def _window(text: str) -> tuple[int, int]:
    m = re.fullmatch(r"([0-9]{1,2})-([0-9]{1,2})", text)
    hours = [int(h) + (12 if int(h) < 7 else 0) for h in m.groups()] if m else [0, 0]
    if not 7 <= hours[0] < hours[1] <= 22:
        raise ValueError(f'"{text[:40]}" should be a window such as 8-12 or 12-4')
    return hours[0], hours[1]


def _word(text: str) -> str:
    if not re.fullmatch(r"[\w &/-]{1,30}", text):
        raise ValueError(f'"{text[:40]}" should be a short word')
    return text.lower()


def _text(text: str) -> str:
    if len(text) > 80:
        raise ValueError("a text is longer than 80 characters")
    return text


READ = {
    "trade": _word, "reason": _word, "value_usd": _whole, "days_waiting": _whole, "last_texted_days": lambda t: _whole(t) if t else None,
    "opted_out": _yes_no, "open_complaint": _yes_no, "day": _day, "window": _window, "texts": _whole, "yes": _whole,
}


def table(name: str, text: str) -> list[dict]:
    want = COLUMNS[name]
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff").strip()), restkey="", restval=None)
    try:
        heads = [h.strip().lower() for h in reader.fieldnames or []]
        if not heads:
            raise InputError(f"The table {name} is empty. It needs the columns {', '.join(want)}.")
        missing = [c for c in want if c not in heads]
        if missing:
            raise InputError(f"The table {name} has no column {', '.join(missing)}.")
        reader.fieldnames = heads
        rows, seen = [], set()
        for raw in reader:
            at = f"Table {name}, line {reader.line_num}"
            if len(rows) >= MAX_ROWS[name]:
                raise InputError(f"The table {name} has more than {MAX_ROWS[name]} rows.")
            if None in raw.values() or "" in raw:
                raise InputError(f"{at}: it has not as many values as there are columns.")
            row = {}
            for column in want:
                value = raw[column].strip()
                if not value and column not in MAY_BE_EMPTY:
                    raise InputError(f"{at}: {column} is empty.")
                try:
                    row[column] = READ.get(column, _text)(value)
                except ValueError as e:
                    raise InputError(f"{at}, {column}: {e}.") from None
            key = tuple(row[k] for k in KEYS[name])
            if key in seen:
                raise InputError(f"{at}: {' '.join(key)} is there twice.")
            if name == "history" and row["yes"] > row["texts"]:
                raise InputError(f"{at}: more homeowners said yes than were texted.")
            seen.add(key)
            rows.append(row)
    except csv.Error as e:
        raise InputError(f"The table {name} cannot be read as CSV: {e}.") from None
    if not rows and name != "history":
        raise InputError(f"The table {name} has no rows.")
    return rows
