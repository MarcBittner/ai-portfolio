"""Reads the four exports as CSV or as cells copied from a spreadsheet."""
import csv
import io
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, ValidationError

from .engine import TRAVEL_KINDS, replay
from .model import Book, Booking, Card, Line, Move

COLUMNS = {
    "cards": ("id", "date", "person", "merchant", "kind", "amount", "team"),
    "bookings": ("id", "booked", "travel", "person", "supplier", "kind", "amount", "team"),
    "people": ("person", "start", "team"),
    "ledger": ("ref", "period", "account", "team", "amount"),
}
SHOWN = {"cards": "Card charges", "bookings": "Travel bookings", "people": "HR teams", "ledger": "Ledger lines"}
LIMIT = {"cards": 2000, "bookings": 1000, "people": 2000, "ledger": 9000}
WORDS = {"greater_than_equal": "is too early or too low", "less_than_equal": "is too late or too high", "string_too_long": "is too long",
         "string_too_short": "is missing", "string_pattern_mismatch": "must look like 2026-12", "literal_error": f"must be one of {', '.join(sorted(set(TRAVEL_KINDS.values())))}"}


class FileError(Exception):
    def __init__(self, problems: list[str]):
        self.problems = problems


def day(text: str) -> date:
    if m := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", text):
        return date(int(m[3]), int(m[1]), int(m[2]))
    return date.fromisoformat(text)


def cents(text: str) -> int:
    clean = text.replace("$", "").replace(" ", "")
    if re.fullmatch(r"\(.*\)", clean):
        clean = "-" + clean[1:-1]
    if not re.fullmatch(r"-?(\d+|\d{1,3}(,\d{3})+)(\.\d{1,2})?", clean):
        raise ValueError
    return int(Decimal(clean.replace(",", "")) * 100)


def table(what: str, text: str) -> list[tuple[int, dict]]:
    text = text.lstrip("\ufeff").replace("\x00", "")
    first = text.strip().split("\n", 1)[0]
    try:
        rows = [(n, [c.strip() for c in row]) for n, row in enumerate(csv.reader(io.StringIO(text), delimiter="\t" if "\t" in first else ","), 1)]
    except csv.Error:
        raise FileError([f"{SHOWN[what]}: this cannot be read as CSV."]) from None
    rows = [(n, row) for n, row in rows if any(row)]
    if not rows:
        return []
    head = [c.lower() for c in rows[0][1]]
    if missing := [c for c in COLUMNS[what] if c not in head]:
        raise FileError([f"{SHOWN[what]}: the first line must name the columns. Missing: {', '.join(missing)}."])
    if len(rows) - 1 > LIMIT[what]:
        raise FileError([f"{SHOWN[what]}: {len(rows) - 1} lines, and the limit is {LIMIT[what]}."])
    return [(n, dict(zip(head, row + [""] * len(head), strict=False))) for n, row in rows[1:]]


def item(what: str, r: dict) -> BaseModel:
    if what == "cards":
        return Card(id=r["id"], date=day(r["date"]), person=r["person"], merchant=r["merchant"], kind=r["kind"].lower(), amount=cents(r["amount"]), team=r["team"])
    if what == "bookings":
        return Booking(id=r["id"], date=day(r["booked"]), travel=day(r["travel"]), person=r["person"], supplier=r["supplier"], kind=r["kind"].lower(),
                       amount=cents(r["amount"]), team=r["team"], cancelled=r.get("status", "").lower() in ("cancelled", "canceled"))
    if what == "people":
        return Move(person=r["person"], start=day(r["start"]), team=r["team"])
    return Line(ref=r["ref"], key=r.get("key", ""), run=r.get("run", "") or "pasted", period=r["period"], account=r["account"], team=r["team"], amount=cents(r["amount"]))


def read(texts: dict[str, str], book: Book) -> Book:
    found: dict[str, list] = {}
    problems = []
    for what in COLUMNS:
        found[what] = []
        try:
            rows = table(what, texts.get(what, ""))
        except FileError as e:
            problems += e.problems
            continue
        for n, r in rows:
            where = f"{SHOWN[what]}, line {n}"
            try:
                found[what].append(item(what, r))
            except ValidationError as e:
                problems += [f"{where}: {x['loc'][0]} {WORDS.get(x['type'], 'cannot be read')}." for x in e.errors()]
            except (ValueError, InvalidOperation):
                problems.append(f"{where}: dates must look like 2026-12-31 and amounts like 1,234.50.")
    if not found["people"] and not problems:
        problems.append("HR teams: at least one line is needed.")
    if not found["cards"] and not found["bookings"] and not problems:
        problems.append("There is no card charge and no booking.")
    if problems:
        raise FileError(problems[:10] + ([f"And {len(problems) - 10} more."] if len(problems) > 10 else []))
    try:
        fresh = Book.model_validate(book.model_dump() | {k: [x.model_dump() for x in v] for k, v in found.items()})
    except ValidationError as e:
        raise FileError([x["msg"].removeprefix("Value error, ") for x in e.errors()][:5]) from None
    if not texts.get("ledger", "").strip():
        fresh = fresh.model_copy(update={"ledger": [x.model_copy(update={"run": "live rules"}) for x in replay(fresh, fresh.live)]})
    return fresh


def write(book: Book) -> dict[str, str]:
    def out(what: str, rows: list[list]) -> str:
        buffer = io.StringIO()
        w = csv.writer(buffer, lineterminator="\n")
        w.writerow([*COLUMNS[what], *({"bookings": ["status"], "ledger": ["run", "key"]}.get(what, []))])
        w.writerows(rows)
        return buffer.getvalue()

    def money(c: int) -> str:
        return f"{Decimal(c) / 100:.2f}"

    return {
        "cards": out("cards", [[c.id, c.date, c.person, c.merchant, c.kind, money(c.amount), c.team] for c in book.cards]),
        "bookings": out("bookings", [[b.id, b.date, b.travel, b.person, b.supplier, b.kind, money(b.amount), b.team, "cancelled" if b.cancelled else ""] for b in book.bookings]),
        "people": out("people", [[m.person, m.start, m.team] for m in book.people]),
        "ledger": out("ledger", [[x.ref, x.period, x.account, x.team, money(x.amount), x.run, x.key] for x in book.ledger]),
    }
