"""Numbers and dates as people write them in an email."""
import re
from dataclasses import dataclass
from datetime import date, timedelta

from .catalogue import TODAY

_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen".split())}
_TENS = {w: (i + 2) * 10 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|" \
         r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"

NUMBER = re.compile(
    r"(?<![\w.-])(?<!\d,)(?P<digits>\d{1,3}(?:,\d{3})+|\d+)(?P<dozen1> dozen)?(?![\w%]|[.,]\d)"
    rf"|\b(?P<tens>{'|'.join(_TENS)})(?:[ -](?P<ones>{'|'.join(list(_UNITS)[1:10])}))?\b"
    rf"|\b(?P<unit>{'|'.join(_UNITS)})(?P<dozen2> dozen)?\b"
    r"|\b(?P<word>(?:a )?couple(?: of)?|(?:a )?pair(?: of)?|(?:half a|a|another) dozen|dozen|another|an?)\b", re.I)
DATE = re.compile(rf"\b(?P<iso>\d{{4}}-\d\d-\d\d)\b|\b(?P<d1>\d{{1,2}})(?:st|nd|rd|th)?(?: of)? (?P<m1>{_MONTH})\b"
                  rf"|\b(?P<m2>{_MONTH})\.? (?P<d2>\d{{1,2}})(?:st|nd|rd|th)?\b", re.I)
SHIFT = re.compile(r"(?P<n>\d+|an?|one|two|three|four|five|six|seven) days? (?P<way>earlier|sooner|later)", re.I)


@dataclass(frozen=True)
class Number:
    start: int
    end: int
    value: int
    weak: bool  # "a" and "another" may mean one, or nothing


def numbers(text: str) -> list[Number]:
    out = []
    for m in NUMBER.finditer(text):
        g = m.groupdict()
        weak = False
        if g["digits"]:
            v = int(g["digits"].replace(",", "")) * (12 if g["dozen1"] else 1)
        elif g["tens"]:
            v = _TENS[g["tens"].lower()] + (_UNITS[g["ones"].lower()] if g["ones"] else 0)
        elif g["unit"]:
            v = _UNITS[g["unit"].lower()] * (12 if g["dozen2"] else 1)
            weak = v == 1
        else:
            w = g["word"].lower()
            v = 6 if "half" in w else 12 if "dozen" in w else 2 if "couple" in w or "pair" in w else 1
            weak = v == 1
        out.append(Number(m.start(), m.end(), v, weak))
    return out


def dates(text: str, base: date | None = None) -> list[tuple[int, int, date]]:
    """Dates in the text. "Two days earlier" counts from base."""
    out = []
    for m in DATE.finditer(text):
        try:
            if m["iso"]:
                d = date.fromisoformat(m["iso"])
            else:
                month = _MONTHS.index((m["m1"] or m["m2"])[:3].lower()) + 1
                d = date(TODAY.year, month, int(m["d1"] or m["d2"]))
        except ValueError:
            continue
        out.append((m.start(), m.end(), d))
    if base:
        for m in SHIFT.finditer(text):
            w = m["n"].lower()
            n = int(w) if w.isdigit() else _UNITS.get(w, 1)
            if n > 365:
                continue
            out.append((m.start(), m.end(), base + timedelta(days=n if m["way"].lower() == "later" else -n)))
    return sorted(out)


def day(d: date) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def money(v: float) -> str:
    return f"{'-' if v < 0 else ''}${abs(round(v)):,}"
