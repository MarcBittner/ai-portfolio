"""The book of policies: what each one pays, how its customer pays, and which changes came in during the term."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date
from decimal import InvalidOperation

from .plan import InputError, cents

MAX_ACCOUNTS = 200
MAX_BOOK = 60_000
COLUMNS = ["account", "effective", "premium", "pays", "endorsements"]


@dataclass(frozen=True)
class Habit:
    """How the customer pays an invoice: on its due date, or so many days after it was sent."""

    after_invoice: int | None = None
    stops_after: int | None = None
    short: int = 0

    @property
    def pays_in_full(self) -> bool:
        return self.stops_after is None and self.short == 0


@dataclass(frozen=True)
class Account:
    number: str
    effective: date
    premium: int
    habit: Habit
    habit_text: str
    endorsements: tuple[tuple[date, int], ...]

    @property
    def expires(self) -> date:
        try:
            return self.effective.replace(year=self.effective.year + 1)
        except ValueError:
            return date(self.effective.year + 1, 3, 1)


def _habit(text: str, where: str) -> Habit:
    if text == "due date":
        return Habit()
    if m := re.fullmatch(r"stops after (\d{1,2})", text):
        return Habit(stops_after=int(m[1]))
    if m := re.fullmatch(r"invoice\+(\d{1,2})(?: short (\d{1,4}\.\d\d))?", text):
        return Habit(after_invoice=int(m[1]), short=cents(m[2]) if m[2] else 0)
    raise InputError(
        f'{where}, pays: "{text[:60]}" is not known. Write "due date", "invoice+12", "invoice+12 short 3.00" or "stops after 4".'
    )


def _date(text: str, where: str) -> date:
    try:
        day = date.fromisoformat(text)
    except ValueError:
        day = None
    if day is None or not 2000 <= day.year <= 2100 or len(text) != 10:
        raise InputError(f'{where}: "{text[:40]}" is not a date such as 2026-03-10.')
    return day


def _money(text: str, where: str) -> int:
    try:
        return cents(text)
    except (InvalidOperation, ValueError, OverflowError):
        raise InputError(f'{where}: "{text[:40]}" is not an amount such as 1840.00.') from None


def read_book(text: str) -> list[Account]:
    if len(text) > MAX_BOOK:
        raise InputError(f"Policies: the list is longer than {MAX_BOOK:,} characters.")
    try:
        rows = [r for r in csv.reader(io.StringIO(text.strip())) if any(c.strip() for c in r)]
    except csv.Error:
        raise InputError("Policies: this is not a CSV list.") from None
    if not rows or [c.strip().lower() for c in rows[0]] != COLUMNS:
        raise InputError(f"Policies: the first line must be {','.join(COLUMNS)}")
    if not 1 <= len(rows) - 1 <= MAX_ACCOUNTS:
        raise InputError(f"Policies: the list has {len(rows) - 1} policies. It needs 1 to {MAX_ACCOUNTS}.")
    accounts: list[Account] = []
    seen: set[str] = set()
    for line, row in enumerate(rows[1:], 2):
        where = f"Policies, row {line}"
        cells = [c.strip() for c in row] + [""] * (len(COLUMNS) - len(row))
        if len(cells) > len(COLUMNS):
            raise InputError(f"{where}: it has {len(cells)} columns, not {len(COLUMNS)}. Put ; between endorsements.")
        number, effective_text, premium_text, pays, changes = cells
        if not number or len(number) > 30:
            raise InputError(f"{where}: the account needs a name of 1 to 30 characters.")
        if number in seen:
            raise InputError(f"{where}: account {number} is there twice.")
        seen.add(number)
        effective = _date(effective_text, f"{where}, effective")
        premium = _money(premium_text, f"{where}, premium")
        if not 10_000 <= premium <= 100_000_000:
            raise InputError(f"{where}: the premium must be from 100.00 to 1,000,000.00.")
        account = Account(number, effective, premium, _habit(pays, where), pays, ())
        endorsements = []
        for part in filter(None, (p.strip() for p in changes.split(";"))):
            day_text, _, amount_text = part.partition(" ")
            day = _date(day_text, f"{where}, endorsements")
            amount = _money(amount_text.strip(), f"{where}, endorsements")
            if not effective <= day < account.expires:
                raise InputError(f"{where}: the endorsement of {day} is outside the policy term.")
            if amount == 0 or abs(amount) > premium:
                raise InputError(
                    f"{where}: the endorsement of {day} must change the premium, by no more than the premium itself."
                )
            endorsements.append((day, amount))
        if len(endorsements) > 12:
            raise InputError(f"{where}: more than 12 endorsements.")
        accounts.append(Account(number, effective, premium, account.habit, pays, tuple(sorted(endorsements))))
    return accounts
