"""The checked pairs and the 40 questions, made from the second town. The two share no pair."""

import hashlib
from functools import cache

from .match import KINDS, settle
from .town import TEST_SEED, Building, Record, Town, featured

CHECKED = {"letter": 140, "street": 60, "buildings": 28, "lot": 12}
QUESTIONS = 40
SOURCE_NAMES = {"tax": "county tax roll", "listing": "listing file", "cleanup": "cleanup register"}


def card_text(b: Building) -> str:
    lines = [(f"{' '.join(x for x in (b.number, 'Rear' if b.rear else '', b.predir, b.street, b.suffix) if x)}"
             f"{f', Bldg {b.letter}' if b.letter else ''}, {b.town}, {b.county}. Lot {b.parcel}.")]
    if b.units:
        lines.append(f"Units in this building: {', '.join(b.units)}.")
    lines.append("Other buildings on this lot: " + ("; ".join(b.neighbours) + "." if b.neighbours else "none."))
    if b.other_addresses:
        lines.append("This building is also addressed as: " + "; ".join(
            f"{n} {s} {x}" for _, s, x, n in b.other_addresses) + ".")
    if b.old_street:
        lines.append(f"{b.street} {b.suffix} was called {b.old_street} {b.suffix} until {b.renamed}.")
    if b.history:
        lines.append(f"Lot history: {b.history}")
    return " ".join(lines)


def record_text(r: Record) -> str:
    lot = f"lot {r.parcel}" if r.parcel else "no lot number"
    extra = f" Text: \"{r.note}\"" if r.note else ""
    state = f" {r.status} case." if r.status else ""
    return (f"{SOURCE_NAMES[r.source]}, dated {r.date}.{state} Address as written: \"{r.address}\", "
            f"{r.town}, {r.county}, {lot}.{extra}")


def pair_text(b: Building, r: Record) -> str:
    return f"BUILDING: {card_text(b)}\nRECORD: {record_text(r)}"


def pair_id(b: Building, r: Record) -> str:
    return "p" + hashlib.sha256(pair_text(b, r).encode()).hexdigest()[:10]


@cache
def second_town() -> tuple:
    """(checked pairs, questions). A pair is (id, text, kind, truly_same)."""
    town = Town(TEST_SEED)
    first = featured(town)
    checked, have, seen = [], dict.fromkeys(KINDS, 0), set()
    while any(have[k] < CHECKED[k] for k in KINDS):
        q = town.make()
        for r in q.records:
            s = settle(q.building, r)
            i = pair_id(q.building, r)
            if s.verdict is None and have[s.kind] < CHECKED[s.kind] and i not in seen:
                seen.add(i)
                have[s.kind] += 1
                checked.append((i, pair_text(q.building, r), s.kind, r.truth == q.building.key))
    questions = [first] + [town.make() for _ in range(QUESTIONS - 1)]
    return tuple(checked), tuple(questions)


def question_pairs() -> list:
    """Every pair of the 40 questions that code cannot settle."""
    out = []
    for q in second_town()[1]:
        for r in q.records:
            s = settle(q.building, r)
            if s.verdict is None:
                out.append((pair_id(q.building, r), pair_text(q.building, r), s.kind, r.truth == q.building.key))
    return out
