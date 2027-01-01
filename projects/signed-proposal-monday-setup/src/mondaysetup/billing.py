"""Invoice dates and amounts from the signed terms. Decimal throughout, rounded once per line to the cent."""

import calendar
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def add_months(day: date, months: int) -> tuple[int, int]:
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return year, month + 1


def end_of_term(start: date, term: dict) -> date:
    if term["kind"] == "calendar_months":
        return month_end(*add_months(start, term["months"] - 1))
    year, month = (int(x) for x in term["month"].split("-"))
    return month_end(year, month)


@dataclass
class Terms:
    start: date
    end: date
    fee: Decimal
    invoice_day: int = 1
    setup: Decimal | None = None
    setup_second: int | None = None  # number of the invoice that carries the second half
    discount: tuple[Decimal, int] | None = None  # percent, first n invoices
    rise: tuple[Decimal, date, str | None] | None = None  # percent, prices set on, not before "MM-DD"
    hours: tuple[int, Decimal] | None = None  # included a month, rate above


@dataclass
class Line:
    label: str
    amount: Decimal


@dataclass
class Invoice:
    n: int
    date: date
    month: str
    lines: list[Line]

    @property
    def amount(self) -> Decimal:
        return sum((line.amount for line in self.lines), Decimal("0.00"))


@dataclass
class Item:
    """One HubSpot line item: `months` equal charges of `price`, or a single one when not recurring."""

    name: str
    price: Decimal
    months: int
    start: date
    recurring: bool


def months_of(t: Terms) -> list[tuple[int, int]]:
    count = (t.end.year - t.start.year) * 12 + t.end.month - t.start.month + 1
    return [add_months(t.start, i) for i in range(count)]


def rise_date(t: Terms) -> date | None:
    if not t.rise:
        return None
    _, priced_on, not_before = t.rise
    year = priced_on.year + 1
    anniversary = date(year, priced_on.month, min(priced_on.day, calendar.monthrange(year, priced_on.month)[1]))
    if not_before:
        month, day = (int(x) for x in not_before.split("-"))
        anniversary = max(anniversary, date(year, month, day))
    return anniversary


def share_of(t: Terms, year: int, month: int) -> tuple[int, int]:
    """Days served and days in the month."""
    last = month_end(year, month)
    first = max(t.start, date(year, month, 1))
    return (min(t.end, last) - first).days + 1, last.day


def risen(t: Terms, year: int, month: int) -> bool:
    when = rise_date(t)
    return when is not None and date(year, month, 1) >= when


def service_charge(t: Terms, index: int, year: int, month: int) -> tuple[Decimal, str]:
    amount, notes = t.fee, []
    if risen(t, year, month):
        amount = amount * (100 + t.rise[0]) / 100
        notes.append(f"after the {t.rise[0]:g}% rise")
    if t.discount and index < t.discount[1]:
        amount = amount * (100 - t.discount[0]) / 100
        notes.append(f"{t.discount[0]:g}% off")
    served, days = share_of(t, year, month)
    if served < days:
        amount = amount * served / days
        notes.append(f"{served} of {days} days")
    return cents(amount), ", ".join(notes)


def setup_parts(t: Terms) -> list[tuple[int, Decimal, str]]:
    """(invoice number, amount, label) for the set-up fee."""
    if not t.setup:
        return []
    if not t.setup_second:
        return [(1, cents(t.setup), "Set-up fee")]
    first = cents(t.setup / 2)
    return [(1, first, "Set-up fee, first half"), (t.setup_second, cents(t.setup) - first, "Set-up fee, second half")]


def schedule(t: Terms, usage: dict[str, Decimal] | None = None) -> list[Invoice]:
    """Every invoice of the term. `usage` maps "YYYY-MM" to hours worked; extra hours bill the month after."""
    rows: list[Invoice] = []
    months = months_of(t)
    for index, (year, month) in enumerate(months):
        day = t.start if index == 0 and t.start.day > 1 else date(year, month, t.invoice_day)
        amount, note = service_charge(t, index, year, month)
        lines = [Line("Monthly service" + (f" ({note})" if note else ""), amount)]
        lines += [Line(label, part) for number, part, label in setup_parts(t) if number == index + 1]
        if usage and t.hours and index:
            earlier = date(*months[index - 1], 1)
            extra = usage.get(f"{earlier:%Y-%m}", 0) - t.hours[0]
            if extra > 0:
                label = f"{extra:g} extra hours worked in {earlier:%B %Y}"
                lines.append(Line(label, cents(extra * t.hours[1])))
        rows.append(Invoice(index + 1, day, f"{year}-{month:02d}", lines))
    return rows


def contract_total(t: Terms) -> Decimal:
    """The value of the term, counted by kind of month rather than by walking the invoices."""
    months = months_of(t)
    kinds: dict[tuple, int] = {}
    for index, (year, month) in enumerate(months):
        discounted = bool(t.discount and index < t.discount[1])
        key = (risen(t, year, month), discounted, share_of(t, year, month))
        kinds[key] = kinds.get(key, 0) + 1
    total = cents(t.setup) if t.setup else Decimal("0.00")
    for (after_rise, discounted, (served, days)), count in kinds.items():
        price = t.fee * ((100 + t.rise[0]) if after_rise else 100) / 100
        price = price * ((100 - t.discount[0]) if discounted else 100) / 100
        total += count * cents(price * served / days)
    return total


def line_items(t: Terms) -> list[Item]:
    items: list[Item] = []
    running: Item | None = None  # the recurring item still growing
    for index, row in enumerate(schedule(t)):
        price = row.lines[0].amount
        year, month = (int(x) for x in row.month.split("-"))
        served, days = share_of(t, year, month)
        if served < days:
            items.append(Item(f"Monthly service, {row.month} ({served} of {days} days)", price, 1, row.date, False))
        elif running and running.price == price:
            running.months += 1
        else:
            running = Item("Monthly service", price, 1, row.date, True)
            items.append(running)
        for number, part, label in setup_parts(t):
            if number == index + 1:
                items.append(Item(label, part, 1, row.date, False))
    return items
