"""The two tables of one month end, read into lines with Decimal amounts."""

import csv
import io
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

COLUMNS = ["line", "date", "kind", "security", "shares", "price", "amount", "ref", "due", "text"]
EVENTS = ("money", "trade", "dividend", "split")
SIDES = ("bank", "books")

# Weekdays on which the New York Stock Exchange is closed (nyse.com/markets/hours-calendars).
HOLIDAYS = frozenset(map(date.fromisoformat, [
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19",
    "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25", "2027-01-01", "2027-01-18",
]))

ZERO = Decimal(0)


def delivery_day(traded: date) -> date:
    """One business day after the trade (17 CFR 240.15c6-1)."""
    day = traded + timedelta(days=1)
    while day.weekday() >= 5 or day in HOLIDAYS:
        day += timedelta(days=1)
    return day


@dataclass(frozen=True)
class Line:
    side: str
    number: int
    date: date
    kind: str
    security: str
    shares: Decimal
    price: Decimal
    amount: Decimal
    ref: str
    due: date | None
    text: str

    @property
    def id(self) -> str:
        return f"{self.side} {self.number}"

    @property
    def content(self) -> tuple:
        """Everything but the line number, so that the order of the lines can decide nothing."""
        return (self.side, self.kind, self.security, self.date.isoformat(), str(self.amount), str(self.shares),
                str(self.price), self.ref, str(self.due), self.text)


@dataclass(frozen=True)
class Month:
    fund: str
    month_end: date
    shares_out: Decimal
    bank: tuple[Line, ...]
    books: tuple[Line, ...]

    def line(self, line_id: str) -> Line | None:
        for line in (*self.bank, *self.books):
            if line.id == line_id:
                return line
        return None

    def side(self, side: str) -> tuple[Line, ...]:
        return self.bank if side == "bank" else self.books


def _read(side: str, text: str) -> tuple[Line, ...]:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames != COLUMNS:
        raise ValueError(f"{side}: the columns must be {','.join(COLUMNS)}")
    lines = []
    for row in reader:
        lines.append(Line(
            side, int(row["line"]), date.fromisoformat(row["date"]), row["kind"], row["security"],
            Decimal(row["shares"] or 0), Decimal(row["price"] or 0), Decimal(row["amount"] or 0),
            row["ref"], date.fromisoformat(row["due"]) if row["due"] else None, row["text"],
        ))
    return tuple(lines)


def _check_balances(side: str, lines: tuple[Line, ...]) -> None:
    opening = [x.amount for x in lines if x.kind == "opening_cash"]
    closing = [x.amount for x in lines if x.kind == "closing_cash"]
    if opening and closing:
        moved = sum((x.amount for x in lines if x.kind in ("money", "trade", "dividend")), ZERO)
        if opening[0] + moved != closing[0]:
            raise ValueError(f"{side}: opening money plus the lines is not the closing money")


def month(meta: dict, bank_csv: str, books_csv: str) -> Month:
    bank, books = _read("bank", bank_csv), _read("books", books_csv)
    _check_balances("bank", bank)
    _check_balances("books", books)
    openings = [[x.amount for x in side if x.kind == "opening_cash"] for side in (bank, books)]
    if openings[0] != openings[1]:
        raise ValueError("the two files do not open with the same money")
    return Month(meta["fund"], date.fromisoformat(meta["month_end"]), Decimal(meta["shares_out"]), bank, books)
