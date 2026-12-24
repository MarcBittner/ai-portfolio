"""Dates and money as people write them in English and Russian."""
import re
from datetime import date

MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December"]
MONTHS_RU = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября",
             "ноября", "декабря"]
STEMS = [(m.lower(), i + 1) for i, m in enumerate(MONTHS_EN)] + [(m[:3].lower(), i + 1) for i, m in enumerate(MONTHS_EN)]
STEMS += [(m, i + 1) for i, m in enumerate(MONTHS_RU)]
MONTH = "|".join(sorted((s for s, _ in STEMS), key=len, reverse=True))
DATE = re.compile(
    rf"\b(?P<iso>\d{{4}}-\d{{2}}-\d{{2}})\b|\b(?P<d1>\d{{1,2}})[./](?P<m1>\d{{1,2}})[./](?P<y1>\d{{4}})\b"
    rf"|\b(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?\s+(?P<m2>{MONTH})\b\.?,?(?:\s+(?P<y2>\d{{4}}))?"
    rf"|\b(?P<m3>{MONTH})\b\.?\s+(?P<d3>\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(?P<y3>\d{{4}}))?", re.IGNORECASE)
MONEY = re.compile(r"(?P<pre>[$€₸]|USD|EUR|KZT)?\s*(?P<n>\d[\d\s,.]*\d|\d)\s*(?P<k>k\b|m\b|тыс\.?|млн\.?|thousand|million)?\s*"
                   r"(?P<post>\$|€|₸|USD|EUR|KZT|dollars?|долл\w*|тенге|tenge|руб\w*|сум\b|euros?)?", re.IGNORECASE)
DOLLAR = re.compile(r"^(\$|usd|dollars?|долл\w*)$", re.IGNORECASE)


def dates(text: str, as_of: date) -> list[date]:
    """Every real date in the text. Without a year it is the next such day after `as_of`."""
    out = []
    for m in DATE.finditer(text):
        try:
            if m["iso"]:
                out.append(date.fromisoformat(m["iso"]))
            elif m["d1"]:
                out.append(date(int(m["y1"]), int(m["m1"]), int(m["d1"])))
            else:
                day, name, year = (m["d2"], m["m2"], m["y2"]) if m["d2"] else (m["d3"], m["m3"], m["y3"])
                month = dict(STEMS)[name.lower()]
                found = date(int(year) if year else as_of.year, month, int(day))
                out.append(found if year or found >= as_of else found.replace(year=as_of.year + 1))
        except ValueError:
            continue
    return out


def money(text: str) -> tuple[list[int], list[str]]:
    """Dollar amounts, and the amounts in other currencies that were left alone."""
    usd, other = [], []
    for m in MONEY.finditer(DATE.sub(" ", text)):
        unit = m["pre"] or m["post"]
        if not unit:
            continue
        if not DOLLAR.match(unit):
            other.append(m[0].strip())
            continue
        digits = re.sub(r"\s", "", m["n"])
        digits = re.sub(r"[.,](?=\d{3}(\D|$))", "", digits).replace(",", ".")
        try:
            n = float(digits)
        except ValueError:
            continue
        k = (m["k"] or "").lower()
        usd.append(round(n * (1000 if k.startswith(("k", "тыс", "tho")) else 1_000_000 if k else 1)))
    return usd, other


def show(iso: str, language: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {(MONTHS_RU if language == 'ru' else MONTHS_EN)[d.month - 1]} {d.year}"
