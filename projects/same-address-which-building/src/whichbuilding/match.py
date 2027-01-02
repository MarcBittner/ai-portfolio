"""What code settles without a model, and which of four kinds the rest is."""

from dataclasses import dataclass

from .address import Address, parse, street_key
from .town import DIR, Building, Record

KINDS = {
    "letter": "Unit or building letter missing or different",
    "street": "Street written otherwise",
    "buildings": "Several buildings on a lot, or two addresses",
    "lot": "Lot split or merged since the record",
}


@dataclass(frozen=True)
class Settled:
    verdict: str | None  # "same", "different", or None: a model's job
    reason: str
    kind: str | None = None


def other(reason: str) -> Settled:
    return Settled("different", reason)


def streets(b: Building) -> dict:
    """Every street name the building answers to, with its house number there."""
    known = {street_key(b.street): b.number}
    if b.old_street:
        known[street_key(b.old_street)] = b.number
    for _, street, _, number in b.other_addresses:
        known[street_key(street)] = number
    return known


def twin_at_number(b: Building) -> bool:
    """Another building at the same house number, told apart only by "Rear" or a letter."""
    return b.rear or bool(b.letter) or any(parse(n.split(":")[0].split(" with ")[0]).number == b.number
                                           for n in b.neighbours)


def difference(b: Building, a: Address) -> str:
    """In plain words, how the record is written differently from the building asked about."""
    found = []
    if a.rear != b.rear:
        found.append('written with "Rear"' if a.rear else 'written without "Rear"')
    if a.letter != b.letter:
        found.append(f"written as building {a.letter}" if a.letter else "no building letter")
    if a.unit and b.units and a.unit not in b.units:
        found.append(f"suite {a.unit} is not one of this building's")
    if b.old_street and a.street == street_key(b.old_street):
        found.append(f"written under the street's earlier name, {b.old_street}")
    elif a.street and a.street != street_key(b.street):
        found.append("written under another street")
    if a.is_range:
        found.append(f"written as the range {a.number}")
    if b.predir and not a.predir:
        found.append(f"no {DIR[b.predir]} in the address")
    if not a.number:
        found.append("no house number")
    return "; ".join(found) or "the lot has more than one building or address"


def settle(b: Building, r: Record) -> Settled:
    a = parse(r.address)
    if r.county != b.county:
        return other(f"Another county ({r.county}), even where the numbers read alike")
    if r.town != b.town:
        return other(f"Another town: {r.town}")
    if a.predir and b.predir and a.predir != b.predir:
        return other(f"Same street name, but {DIR[a.predir]}, not {DIR[b.predir]}: another building")

    if r.parcel in b.former_parcels:
        return Settled(None, "filed under a lot number that no longer exists", "lot")

    known = streets(b)
    several = bool(b.neighbours or b.other_addresses)
    if a.street not in known:
        if r.parcel == b.parcel and several:
            return Settled(None, "same lot, another street name", "buildings")
        return other("Another street")
    number = known[a.street]
    if not a.number:
        if r.parcel == b.parcel:
            return Settled(None, "no house number", "buildings")
        return other("No house number, and another lot")
    if not a.covers(number):
        return other(f"Another house number: {a.number}, not {number}")

    by_alternate = a.street in {street_key(s) for _, s, _, _ in b.other_addresses}
    unit_unknown = bool(a.unit and b.units and a.unit not in b.units)
    old_name = bool(b.old_street) and a.street == street_key(b.old_street)
    exact = (
        a.street == street_key(b.street) and not a.is_range and a.rear == b.rear and a.letter == b.letter
        and a.predir == b.predir and a.suffix in (b.suffix, "") and not unit_unknown and not several
        and (r.parcel == b.parcel or (not r.parcel and not b.history))
    )
    if exact:
        return Settled("same", "The same address, and the lot has only this building")

    why = difference(b, a)
    if b.history:
        return Settled(None, why, "lot")
    if a.rear != b.rear or a.letter != b.letter or unit_unknown:
        return Settled(None, why, "letter")
    if old_name or a.is_range:
        return Settled(None, why, "street")
    if by_alternate:
        return Settled(None, why, "buildings")
    if twin_at_number(b):
        return Settled(None, why, "letter")
    if several:
        return Settled(None, why, "buildings")
    return Settled(None, why, "street")
