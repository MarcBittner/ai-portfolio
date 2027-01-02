"""One written form for an address: suffixes, directions and unit words."""

import re
from dataclasses import dataclass

DIRECTIONS = {"n": "N", "north": "N", "s": "S", "south": "S", "e": "E", "east": "E", "w": "W", "west": "W"}
SUFFIXES = {"st": "Street", "street": "Street", "rd": "Road", "road": "Road", "ave": "Avenue", "avenue": "Avenue",
            "blvd": "Boulevard", "boulevard": "Boulevard", "way": "Way"}
UNIT = re.compile(r",?\s*(?:\bsuite\b|\bste\b|\bunit\b|#)\.?\s*(\w+)", re.IGNORECASE)
LETTER = re.compile(r",?\s*\b(?:bldg|building)\b\.?\s*([a-z])\b", re.IGNORECASE)
REAR = re.compile(r"\(?\brear\b(?:\s+yard)?\)?", re.IGNORECASE)
LOT = re.compile(r",?\s*\blot\s+(\d{3}-\d{3}-\d{2})", re.IGNORECASE)
NUMBER = re.compile(r"^\s*(\d+(?:\s*-\s*\d+)?)\b")


def street_key(name: str) -> str:
    # A hyphen in a street name is mostly a matter of taste; in a house number it is not.
    return " ".join(name.lower().replace("-", " ").split())


@dataclass(frozen=True)
class Address:
    number: str = ""
    low: int = 0
    high: int = 0
    predir: str = ""
    street: str = ""
    suffix: str = ""
    rear: bool = False
    letter: str = ""
    unit: str = ""

    @property
    def is_range(self) -> bool:
        return self.high > self.low

    def covers(self, number: str) -> bool:
        """Whether a house number is this one, or inside this range on the same side of the street."""
        if not self.is_range:
            return self.number == number
        if not number.isdigit():
            return False
        n = int(number)
        return self.low <= n <= self.high and n % 2 == self.low % 2


def parse(text: str) -> Address:
    text = text.replace("(whole lot)", "")
    text = LOT.sub("", text)
    unit = letter = ""
    if found := UNIT.search(text):
        unit, text = found.group(1), UNIT.sub("", text)
    if found := LETTER.search(text):
        letter, text = found.group(1).upper(), LETTER.sub("", text)
    rear = bool(REAR.search(text))
    text = REAR.sub("", text)
    number, low, high = "", 0, 0
    if found := NUMBER.match(text):
        number = re.sub(r"\s", "", found.group(1))
        text = text[found.end():]
        head, _, tail = number.partition("-")
        low = int(head)
        # "100-120" is a range; "289-01" is one door.
        if tail and not tail.startswith("0") and len(tail) >= len(head) and 0 < int(tail) - low <= 200:
            high = int(tail)
    words = text.replace(",", " ").split()
    predir = ""
    if number and len(words) > 1:
        predir = DIRECTIONS.get(words[0].lower().rstrip("."), "")
        if predir:
            words = words[1:]
    suffix = ""
    if words and words[-1].lower().rstrip(".") in SUFFIXES:
        suffix = SUFFIXES[words[-1].lower().rstrip(".")]
        words = words[:-1]
    return Address(number, low, high, predir, street_key(" ".join(words)), suffix, rear, letter, unit)
