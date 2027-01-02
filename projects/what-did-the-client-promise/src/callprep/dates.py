"""Spoken due dates, worked out from the day of the call. No date said means no date."""

import calendar
import re
from datetime import date, timedelta

MONTHS = [m.lower() for m in calendar.month_name][1:]
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_ONES = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth"]
ORDINALS = {word: n for n, word in enumerate(_ONES, 1)}
ORDINALS |= {
    "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15,
    "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19, "twentieth": 20, "thirtieth": 30,
}
ORDINALS |= {f"twenty[- ]{word}": 20 + n for n, word in enumerate(_ONES, 1)}
ORDINALS |= {"thirty[- ]first": 31}
_DAY = "(?:" + "|".join(sorted(ORDINALS, key=len, reverse=True)) + r"|\d{1,2}(?:st|nd|rd|th)?)"
_MONTH = "(?:" + "|".join(MONTHS) + ")"
_BY = r"(?:(?:by|on|until|before|for)\s+)?"


def _day(word):
    if word[0].isdigit():
        return int(re.match(r"\d+", word).group())
    return next(n for pattern, n in ORDINALS.items() if re.fullmatch(pattern, word))


def _after(call, month, day):
    for year in (call.year, call.year + 1):
        try:
            found = date(year, month, day)
        except ValueError:
            return None
        if found >= call:
            return found
    return None


def _next_day_of_month(call, day):
    for step in range(3):
        month = (call.month - 1 + step) % 12 + 1
        year = call.year + (call.month - 1 + step) // 12
        if day <= calendar.monthrange(year, month)[1] and date(year, month, day) >= call:
            return date(year, month, day)
    return None


def _weekday(call, prefix, name):
    ahead = (WEEKDAYS.index(name) - call.weekday()) % 7
    if ahead == 0 and prefix != "this":
        ahead = 7
    return call + timedelta(days=ahead)


def _friday(call, weeks):
    return call + timedelta(days=4 - call.weekday() + 7 * weeks)


_NUMBERS = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10}

RULES = [
    (rf"{_BY}\b({_MONTH})\s+(?:the\s+)?({_DAY})\b",
     lambda c, m: _after(c, MONTHS.index(m[1]) + 1, _day(m[2]))),
    (rf"{_BY}\bthe\s+({_DAY})\s+of\s+({_MONTH})\b",
     lambda c, m: _after(c, MONTHS.index(m[2]) + 1, _day(m[1]))),
    (rf"\b(?:by|on|until|before)\s+the\s+({_DAY})\b", lambda c, m: _next_day_of_month(c, _day(m[1]))),
    (r"\b(?:(?:by|before|at)\s+)?(?:the\s+)?end of (?:the |this )?month\b",
     lambda c, m: date(c.year, c.month, calendar.monthrange(c.year, c.month)[1])),
    (r"\b(?:(?:by|before)\s+)?(?:the\s+)?end of (?:the )?year\b", lambda c, m: date(c.year, 12, 31)),
    (r"\b(?:(?:by|before)\s+)?(?:the\s+)?(?:end of )?next week\b", lambda c, m: _friday(c, 1)),
    (r"\b(?:(?:by|before)\s+)?(?:the\s+)?end of (?:the |this )?week\b",
     lambda c, m: max(c, _friday(c, 0))),
    (rf"(?:\b(by|on|this|next|before|until|come)\s+)?\b({'|'.join(WEEKDAYS)})\b",
     lambda c, m: _weekday(c, m[1], m[2])),
    (r"\b(?:this|over the) weekend\b", lambda c, m: c + timedelta(days=(6 - c.weekday()) % 7)),
    (r"\bin (a|one|two|three|four|five|six|ten|\d+) (day|week)s?\b",
     lambda c, m: c + timedelta(days=(_NUMBERS.get(m[1]) or int(m[1])) * (7 if m[2] == "week" else 1))),
    (r"\btomorrow\b", lambda c, m: c + timedelta(days=1)),
    (r"\b(?:today|tonight|this (?:morning|afternoon|evening))\b", lambda c, m: c),
]


def due(text, call_date):
    """(the words as said, the date) for the first date in text, or None."""
    lower = text.lower().replace("\u2019", "'")
    for pattern, work_out in RULES:
        match = re.search(pattern, lower)
        if match:
            found = work_out(call_date, match)
            if found:
                return text[match.start() : match.end()].strip(), found
    return None
