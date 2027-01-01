"""Turns the words a note uses for time into the first and last day they could mean."""
import re
from calendar import monthrange
from datetime import date, timedelta

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
SEASONS = {"spring": 3, "summer": 6, "autumn": 9, "fall": 9, "winter": 12}
NUMBERS = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}


def month_span(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, monthrange(year, month)[1])


def months_before(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def resolve(words: str | None, written: date) -> tuple[date, date] | None:
    """None means the words give no date, and nothing may be assumed from them."""
    if not words:
        return None
    low = words.lower()
    year = next((int(y) for y in re.findall(r"\b(?:19|20)\d\d\b", low)), None)
    if low == "yesterday":
        return written - timedelta(1), written - timedelta(1)
    if low == "last week":
        return written - timedelta(14), written - timedelta(1)
    if low == "last month":
        before = months_before(written.replace(day=1), 1)
        return month_span(before.year, before.month)
    ago = re.search(r"\b(\d+|a|one|two|three|four|five|six) (week|month|year)s? ago\b", low)
    if ago:
        n = int(ago[1]) if ago[1].isdigit() else NUMBERS[ago[1]]
        if ago[2] == "week":
            return written - timedelta(7 * n + 7), written - timedelta(max(7 * n - 7, 0))
        if ago[2] == "month":
            return months_before(written, n + 1), months_before(written, n - 1)
        return date(written.year - n - 1, 1, 1), date(written.year - n + 1, 12, 31)
    for season, first in SEASONS.items():
        if re.search(rf"\b{season}\b", low):
            start_year = year or (written.year if date(written.year, first, 1) <= written else written.year - 1)
            start = date(start_year, first, 1)
            end_year, end_month = divmod(start_year * 12 + first - 1 + 2, 12)
            return start, month_span(end_year, end_month + 1)[1]
    for month, name in enumerate(MONTHS, 1):
        # "may" alone is also a verb, so a month needs a word before it or a year.
        if re.search(rf"\b(in|since|last|this|of) {name}\b", low) or (year and name in low):
            return month_span(year or (written.year if month <= written.month else written.year - 1), month)
    if year and re.fullmatch(rf"(in |during )?{year}", low):
        return date(year, 1, 1), date(year, 12, 31)
    return None
