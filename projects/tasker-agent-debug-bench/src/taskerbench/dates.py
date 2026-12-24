"""Suspense wording to a calendar date, and working-day arithmetic."""
import re
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
WORDS = {w: n for n, w in enumerate(["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"], 1)}
WORDS |= {"fifteen": 15, "twenty": 20, "thirty": 30, "forty-five": 45, "sixty": 60}

_MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?" \
       r"|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
# Without a year the month needs a capital letter: "paragraph 2 may be late" is not a date.
_CAP = "(?:" + "|".join(f"(?-i:{m.capitalize()}|{m.upper()})" for m in MONTHS) + r")[a-z]*"
_FORMS = {
    "zulu": rf"(?P<z>\d{{6}})Z\s*(?P<zm>{_MON})\s*(?P<zy>\d{{4}}|\d{{2}})",
    "dmy": rf"(?P<d>\d{{1,2}})\s+(?P<dm>{_MON})\.?,?\s+(?P<dy>\d{{4}}|\d{{2}})(?!\d|:)",
    "mdy": rf"(?P<mm>{_MON})\.?\s+(?P<md>\d{{1,2}}),?\s+(?P<my>\d{{4}})",
    "iso": r"(?P<iso>\d{4}-\d{2}-\d{2})",
    "us": r"(?P<um>\d{1,2})/(?P<ud>\d{1,2})/(?P<uy>\d{4})",
    "span": rf"(?:(?P<n>\d{{1,3}})|(?P<w>{'|'.join(WORDS)})(?:\s*\(\d{{1,3}}\))?)\s+"
            r"(?:(?P<kind>working|business|work|calendar)\s+)?days?",
    "dm": rf"(?P<sd>\d{{1,2}})\s+(?P<sm>{_CAP})",
}
EXPRESSION = re.compile(r"\b(?:" + "|".join(_FORMS.values()) + r")\b", re.IGNORECASE)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta((weekday - first.weekday()) % 7 + 7 * (n - 1))


@lru_cache(maxsize=64)
def holidays(year: int) -> frozenset[date]:
    """US federal holidays observed inside the year."""
    fixed = [date(y, m, d) for y, m, d in
             [(year, 1, 1), (year, 6, 19), (year, 7, 4), (year, 11, 11), (year, 12, 25), (year + 1, 1, 1)]]
    observed = [d + timedelta({5: -1, 6: 1}.get(d.weekday(), 0)) for d in fixed]
    last_may = date(year, 5, 31)
    floating = [_nth_weekday(year, 1, 0, 3), _nth_weekday(year, 2, 0, 3),
                last_may - timedelta(last_may.weekday()), _nth_weekday(year, 9, 0, 1),
                _nth_weekday(year, 10, 0, 2), _nth_weekday(year, 11, 3, 4)]
    return frozenset(d for d in observed + floating if d.year == year)


def is_working(day: date) -> bool:
    return day.weekday() < 5 and day not in holidays(day.year)


def add_working(start: date, n: int) -> date:
    step = timedelta(1 if n > 0 else -1)
    day = start
    for _ in range(abs(n)):
        day += step
        while not is_working(day):
            day += step
    return day


def _central(moment: datetime) -> date:
    """Zulu to US Central. Written out because the slim image carries no time zone files."""
    starts = datetime.combine(_nth_weekday(moment.year, 3, 6, 2), time(tzinfo=UTC)) + timedelta(hours=8)
    ends = datetime.combine(_nth_weekday(moment.year, 11, 6, 1), time(tzinfo=UTC)) + timedelta(hours=7)
    return (moment - timedelta(hours=5 if starts <= moment < ends else 6)).date()


def _year(text: str) -> int:
    return int(text) + (2000 if len(text) == 2 else 0)


def _month(text: str) -> int:
    return MONTHS.index(text[:3].lower()) + 1


def resolve(text: str | None, dated: date, count: str, zulu: str) -> date | None:
    m = EXPRESSION.search(" ".join((text or "").split()))
    if not m:
        return None
    g = m.groupdict()
    try:
        if g["z"]:
            z = g["z"]
            moment = datetime(_year(g["zy"]), _month(g["zm"]), int(z[:2]), int(z[2:4]), int(z[4:]), tzinfo=UTC)
            return _central(moment) if zulu == "local" else moment.date()
        if g["d"]:
            return date(_year(g["dy"]), _month(g["dm"]), int(g["d"]))
        if g["md"]:
            return date(int(g["my"]), _month(g["mm"]), int(g["md"]))
        if g["iso"]:
            return date.fromisoformat(g["iso"])
        if g["ud"]:
            return date(int(g["uy"]), int(g["um"]), int(g["ud"]))
        if g["sd"]:
            day = date(dated.year, _month(g["sm"]), int(g["sd"]))
            return day if day >= dated else day.replace(year=dated.year + 1)
        n = int(g["n"]) if g["n"] else WORDS[g["w"].lower()]
        if (g["kind"] or "calendar").lower() != "calendar" and count == "working":
            return add_working(dated, n)
        return dated + timedelta(n)
    except (ValueError, OverflowError):
        return None
