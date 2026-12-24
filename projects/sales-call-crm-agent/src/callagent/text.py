"""Reads dates, money and speakers out of call text."""
import calendar
import re
from datetime import date, timedelta

MONTHS = {m: i for i, m in enumerate(calendar.month_name) if m} | {m: i for i, m in enumerate(calendar.month_abbr) if m}
DAYS = list(calendar.day_name)
NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
M = "|".join(sorted((m for m in MONTHS), key=len, reverse=True))
D = "|".join(DAYS)
DATE = re.compile(
    rf"(?P<iso>\d{{4}}-\d{{2}}-\d{{2}})"
    rf"|(?:the )?end of (?P<endm>{M})\b"
    rf"|(?:(?P<wd>{D}),? (?:the )?)?(?:(?P<m1>{M})\.? (?P<d1>\d{{1,2}})(?:st|nd|rd|th)?\b"
    rf"|(?P<d2>\d{{1,2}})(?:st|nd|rd|th)? (?:of )?(?P<m2>{M})\b)(?:,? (?P<y>20\d\d))?"
    rf"|(?P<next>next )?(?P<day>{D})\b"
    r"|\b(?P<tom>tomorrow)\b"
    r"|\bin (?P<n>one|two|three|four|five|six|\d{1,2}) (?P<unit>day|week)s?\b")
MONEY = re.compile(r"(?P<cur>[$€£])? ?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?P<k> ?(?:k|K|thousand|million)\b)?"
                   r"(?P<word> (?:dollars|euros|pounds))?")
LINE = re.compile(r"^\s*([^\s:][^:\n]{0,39}):\s+(.+)$")


def _next(month: int, day: int, base: date) -> date | None:
    for year in (base.year, base.year + 1):
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if d >= base:
            return d
    return None


def mentions(text: str, base: date) -> list[dict]:
    """Each date in the text as {date, words, doubt}; doubt says why the words are not one plain date."""
    out = []
    for m in DATE.finditer(text):
        g, d, doubt = m.groupdict(), None, ""
        if g["iso"]:
            try:
                d = date.fromisoformat(g["iso"])
            except ValueError:
                pass
        elif g["endm"]:
            month = MONTHS[g["endm"]]
            year = base.year + (month < base.month)
            d = date(year, month, calendar.monthrange(year, month)[1])
        elif g["m1"] or g["m2"]:
            month, day = MONTHS[g["m1"] or g["m2"]], int(g["d1"] or g["d2"])
            if g["y"]:
                try:
                    d = date(int(g["y"]), month, day)
                except ValueError:
                    pass
            else:
                d = _next(month, day, base)
            if d and g["wd"] and DAYS[d.weekday()] != g["wd"]:
                doubt = f"{long(d)} is a {DAYS[d.weekday()]}, not a {g['wd']}."
        elif g["day"]:
            ahead = (DAYS.index(g["day"]) - base.weekday() - 1) % 7 + 1
            d = base + timedelta(days=ahead)
            if g["next"]:
                doubt = f"“{m[0]}” can mean two dates: {long(d)} or {long(d + timedelta(7))}."
        elif g["tom"]:
            d = base + timedelta(1)
        elif g["n"]:
            d = base + timedelta(int(NUMBERS.get(g["n"], 0) or g["n"]) * (7 if g["unit"] == "week" else 1))
        if d:
            out.append({"date": d, "words": m[0], "doubt": doubt, "at": m.start(), "next": bool(g["next"])})
    return out


def dates(text: str, base: date) -> list[date]:
    return [m["date"] for m in mentions(text, base)]


def money(text: str) -> list[float]:
    out = []
    for m in MONEY.finditer(text):
        if m["cur"] or m["k"] or m["word"]:
            k = (m["k"] or "").strip().lower()
            out.append(float(m["num"].replace(",", "")) * {"": 1, "million": 1_000_000}.get(k, 1000))
    return out


def long(d: date | str) -> str:
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return f"{d:%B} {d.day}, {d.year}"


def mask(text: str) -> str:
    text = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "[email]", text)
    return re.sub(r"(?<![\w$€£,.])(?!\d{4}-\d{2}-\d{2}\b)\+?\(?\d[\d ()./-]{7,}\d", "[phone]", text)


def parse_call(raw: str, our_names: str) -> list[dict]:
    """'Name: words' per line. A line without a name belongs to the one before it."""
    ours = {n.strip().lower() for n in our_names.split(",") if n.strip()}
    lines: list[dict] = []
    for row in raw.splitlines():
        m = LINE.match(row)
        if m:
            name = m[1].strip()
            side = "rep" if name.lower() in ours else "chat" if "chat" in name.lower() else "customer"
            lines.append({"side": side, "speaker": name, "text": m[2].strip()})
        elif row.strip() and lines:
            lines[-1]["text"] += " " + row.strip()
        elif row.strip():
            raise ValueError("The first line has no speaker. Start each line with a name and a colon, like “Dana: We sign on May 4.”")
    if not lines:
        raise ValueError("Paste the call first, one line for each speaker, like “Dana: We sign on May 4.”")
    if not any(x["side"] == "rep" for x in lines):
        raise ValueError("Nobody from our side speaks in this call. Check the names in “Our side speaks as”.")
    if not any(x["side"] == "customer" for x in lines):
        raise ValueError("No customer speaks in this call, so there is nothing to save.")
    return lines
