"""Covers patient names, birth dates and member numbers before anything leaves the server."""

import re
from datetime import date

NUMBER = re.compile(r"\b[A-Z]{1,4}-?\d{5,}\b")
DOT = "•"
SHOWN = 3


def _spellings(born):
    day = date.fromisoformat(born)
    month = day.strftime("%B")
    return [born, f"{day.day} {month} {day.year}", f"{month} {day.day}, {day.year}", day.strftime("%d/%m/%Y"),
            day.strftime("%m/%d/%Y"), day.strftime("%d %b %Y")]


def cover_number(number, shown):
    return "".join(c if i in shown or not c.isalnum() else DOT for i, c in enumerate(number))


def shown_places(number, other=None):
    """The places the repair is about: where two numbers differ, if that is a few; else the last three."""
    if other and len(other) == len(number):
        differing = {i for i, (a, b) in enumerate(zip(number, other, strict=True)) if a != b}
        if 0 < len(differing) <= SHOWN:
            return differing
    return set(range(len(number) - SHOWN, len(number)))


class Masker:
    def __init__(self, bills):
        self.words, self.dates, self.numbers = set(), set(), set()
        for bill in bills:
            names = [bill["patient"]["name"]] + [r["holder"] for r in bill["records"] if r.get("holder")]
            for name in names:
                self.words.update(w for w in re.split(r"[\s-]+", name) if len(w) > 1 and w.rstrip(".") != "Dr")
            self.dates.update(_spellings(bill["patient"]["birth_date"]))
            texts = [r["text"] for r in bill["records"] if r["type"] in ("card", "cover", "message")]
            for text in [bill["claim"]["member_no"], *texts]:
                self.numbers.update(m for m in NUMBER.findall(text) if not m.startswith("AP"))
        self.words = sorted(self.words, key=len, reverse=True)
        self.name_pattern = re.compile(r"\b(" + "|".join(map(re.escape, self.words)) + r")\b", re.IGNORECASE)

    def __call__(self, text, places=None):
        """places maps a member number to the character places that stay readable."""
        places = places or {}
        for day in self.dates:
            text = text.replace(day, f"{DOT * 4}-{DOT * 2}-{DOT * 2}")
        for number in sorted(self.numbers, key=len, reverse=True):
            shown = places.get(number, shown_places(number))
            text = re.sub(re.escape(number), cover_number(number, shown), text, flags=re.IGNORECASE)
        return self.name_pattern.sub(lambda m: m[0][0] + DOT * (len(m[0]) - 1), text)
