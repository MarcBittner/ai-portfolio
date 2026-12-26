"""Reads the dates a caller says as a first and a last possible day, counted from the day of the call."""
import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
MONTHS |= {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m} | {"sept": 9}
NUMBERS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen twenty".split())} | {"a": 1, "an": 1, "couple of": 2, "a couple of": 2, "a couple": 2}
SEASONS = {"spring": (3, 5), "summer": (6, 8), "fall": (9, 11), "autumn": (9, 11)}
MONTH = "(?P<m>" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b\.?"
DAY = r"(?P<d>\d{1,2})(?:st|nd|rd|th)?"
YEAR = r"(?P<y>(?:19|20)\d\d|'\d\d)"
COUNT = r"(?P<n>a couple of|a couple|couple of|\d{1,3}|" + "|".join(NUMBERS) + ")"
FORMS = [(kind, re.compile(rx, re.I)) for kind, rx in [
    ("day", r"\b(?P<y>20\d\d|19\d\d)-(?P<mm>\d\d)-(?P<d>\d\d)\b"),
    ("day", r"\b(?P<mm>\d{1,2})/(?P<d>\d{1,2})/(?P<y>\d{4}|\d\d)\b"),
    ("day", rf"\b{MONTH}\s+(?:the\s+)?{DAY}\b(?!\s*percent|%)(?:,?\s+(?:of\s+)?{YEAR})?"),
    ("day", rf"\b{DAY}\s+(?:of\s+)?{MONTH}(?:,?\s+(?:of\s+)?{YEAR})?"),
    ("month", rf"\b{MONTH}\s+(?:of\s+)?{YEAR}"),
    ("month", rf"\b(?:last|this past|this|in|since|that)\s+{MONTH}"),
    ("season", rf"\b(?P<s>spring|summer|fall|autumn)\s+(?:of\s+)?{YEAR}"),
    ("season", r"\b(?:last|this past|this)\s+(?P<s>spring|summer|fall|autumn)\b"),
    ("ago", rf"\b(?:(?P<how>almost|nearly|over|more than|less than|about|around|maybe)\s+)?{COUNT}\s+"
            r"(?P<u>day|week|month|year)s?\s+ago\b"),
    ("word", r"\b(?P<w>yesterday|today|this morning|last night|last week|last month|last year)\b"),
    ("year", rf"\b(?:in|since|of|during)\s+(?:early\s+|late\s+)?{YEAR}\b"),
]]


@dataclass(frozen=True)
class Span:
    start: date
    end: date


def add_months(day: date, months: int) -> date:
    """Same day of a later month. A day that month lacks becomes its last day: the earlier, safer reading."""
    y, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(y, m + 1, min(day.day, calendar.monthrange(y, m + 1)[1]))


def add_years(day: date, years: int) -> date:
    return add_months(day, 12 * years)


def month_span(y: int, first: int, last: int) -> Span:
    return Span(date(y, first, 1), date(y, last, calendar.monthrange(y, last)[1]))


def _year(raw: str | None) -> int | None:
    if not raw:
        return None
    return int(raw) if len(raw) == 4 else 2000 + int(raw[-2:])


def _ago(g: dict, called: date) -> Span:
    n = NUMBERS.get(g["n"].lower()) if not g["n"].isdigit() else int(g["n"])
    unit, how = g["u"].lower(), (g["how"] or "").lower()
    if unit in ("day", "week"):
        mid, slack = called - timedelta(days=n * (7 if unit == "week" else 1)), timedelta(days=7 if unit == "week" else 1)
        early, late = mid - slack, mid + slack
    else:
        size, slack = (12, 6) if unit == "year" else (1, 1)
        mid = add_months(called, -n * size)
        early, late = add_months(called, -n * size - slack), add_months(called, -n * size + slack)
    if how in ("almost", "nearly", "less than"):
        early = mid
    if how in ("over", "more than"):
        late = mid
    return Span(early, late)


def _span(kind: str, g: dict, called: date) -> Span | None:
    if kind == "ago":
        return _ago(g, called)
    if kind == "word":
        w = g["w"].lower()
        if w == "last year":
            return Span(date(called.year - 1, 1, 1), date(called.year - 1, 12, 31))
        if w == "last month":
            m = add_months(called.replace(day=1), -1)
            return month_span(m.year, m.month, m.month)
        if w == "last week":
            return Span(called - timedelta(days=13), called - timedelta(days=1))
        d = called - timedelta(days=w in ("yesterday", "last night"))
        return Span(d, d)
    year = _year(g.get("y"))
    if kind == "year":
        return Span(date(year, 1, 1), date(year, 12, 31))
    if kind == "season":
        first, last = SEASONS[g["s"].lower()]
        found = month_span(year or called.year, first, last)
        return found if year or found.end < called else month_span(called.year - 1, first, last)
    month = int(g["mm"]) if g.get("mm") else MONTHS[g["m"].lower()]
    if kind == "month":
        found = month_span(year or called.year, month, month)
        return found if year or found.start <= called else month_span(called.year - 1, month, month)
    found = date(year or called.year, month, int(g["d"]))
    if not year and found > called:
        found = date(called.year - 1, month, int(g["d"]))
    return Span(found, found)


def read_dates(text: str, called: date) -> list[Span]:
    out, taken = [], []
    for kind, rx in FORMS:
        for m in rx.finditer(text):
            if any(m.start() < b and a < m.end() for a, b in taken):
                continue
            taken.append(m.span())
            try:
                span = _span(kind, m.groupdict(), called)
            except (ValueError, OverflowError):
                continue
            if span and span.start <= called and span.start.year >= 1950:
                span = Span(span.start, min(span.end, called))
                if span not in out:
                    out.append(span)
    return out
