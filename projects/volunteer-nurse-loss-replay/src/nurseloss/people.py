"""Which records are one nurse. Records are linked for the count; none is changed or merged."""

import re
import unicodedata
from dataclasses import dataclass
from itertools import combinations

from .records import Record


def plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    return re.sub(r"[^a-z]", "", "".join(c for c in text if not unicodedata.combining(c)).lower())


def surname(text: str) -> str:
    """ "Berg, van der", "van der Berg" and "Vanderberg" are one name."""
    head, comma, tail = text.partition(",")
    return plain(f"{tail} {head}" if comma else head)


def digits(phone: str) -> str:
    return re.sub(r"\D", "", phone)


def license_key(r: Record) -> tuple[str, str] | None:
    number = re.sub(r"[^A-Z0-9]", "", r.number.upper())
    return (r.register, number) if number else None


@dataclass
class Pair:
    a: Record
    b: Record
    agree: list
    differ: list
    strong: bool
    contradiction: bool
    confirmed: tuple | None = None  # (by, day)


@dataclass
class Grouped:
    units: list  # each a list of records of one nurse, as far as can be told
    joined: list  # pairs from two files or two applications that are counted once
    waiting: list  # pairs a person has to look at


def compare(a: Record, b: Record) -> Pair | None:
    """None: nothing suggests that these two are one person."""
    checks = {
        "license number": license_key(a) is not None and license_key(a) == license_key(b),
        "first name": plain(a.first) == plain(b.first),
        "last name": surname(a.last) == surname(b.last),
        "birth date": a.born == b.born,
        "email": bool(a.email) and a.email.strip().lower() == b.email.strip().lower(),
        "phone": bool(digits(a.phone)) and digits(a.phone) == digits(b.phone),
        "country": a.country == b.country,
    }
    reached = checks["email"] or checks["phone"]
    strong = checks["license number"] or (checks["birth date"] and reached)
    same_name = checks["first name"] and checks["last name"]
    if not (strong or reached or same_name):
        return None
    agree = [name for name, ok in checks.items() if ok]
    differ = [name for name, ok in checks.items() if not ok]
    two_numbers = a.register == b.register and license_key(a) != license_key(b)
    if two_numbers:
        differ.append("two numbers in one register")
    contradiction = two_numbers or not checks["first name"] or not checks["birth date"]
    return Pair(a, b, agree, differ, strong, contradiction)


def group(records: list[Record], confirmed: list[tuple]) -> Grouped:
    by_person = {frozenset((a, b)): (by, day) for a, b, by, day in confirmed}
    pairs = []
    for a, b in combinations(records, 2):
        pair = compare(a, b)
        if pair:
            pair.confirmed = by_person.get(frozenset((a.id, b.id)))
            pairs.append(pair)
    unit = {r.id: [r] for r in records}
    against = {frozenset((p.a.id, p.b.id)) for p in pairs if p.contradiction and not p.confirmed}
    for p in sorted(pairs, key=lambda p: p.confirmed is None):
        if not (p.confirmed or (p.strong and not p.contradiction)):
            continue
        left, right = unit[p.a.id], unit[p.b.id]
        # A third record must not carry two people into one who contradict each other.
        if left is right or any(frozenset((x.id, y.id)) in against for x in left for y in right):
            continue
        left.extend(right)
        for r in right:
            unit[r.id] = left
    units = list({id(u): u for u in unit.values()}.values())
    joined = [p for p in pairs if unit[p.a.id] is unit[p.b.id]]
    waiting = [p for p in pairs if unit[p.a.id] is not unit[p.b.id]]
    return Grouped(units, joined, waiting)
