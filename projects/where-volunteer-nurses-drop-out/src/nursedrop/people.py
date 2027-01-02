"""Which records are one nurse. Records are linked for the count only, never merged or changed."""
import unicodedata
from dataclasses import dataclass


@dataclass
class Pair:
    a: str
    b: str
    kind: str  # joined | confirmed | waits
    agrees: list
    differs: list
    by: str = ""
    on: str = ""


def fold(name):
    if "," in name:
        last, _, prefix = name.partition(",")
        name = f"{prefix} {last}"
    plain = unicodedata.normalize("NFKD", name)
    return "".join(ch for ch in plain.lower() if ch.isalpha() and not unicodedata.combining(ch))


def facts(contact, record):
    return {"first name": fold(contact["FirstName"]), "last name": fold(contact["LastName"]),
            "birth date": contact["Birthdate"], "email": contact["Email"].strip().lower(),
            "phone": "".join(ch for ch in contact["Phone"] if ch.isdigit()),
            "register": record.register, "number": record.license}


def compare(x, y):
    """What agrees, what does not, and whether the two may be counted as one."""
    same = {k: x[k] == y[k] for k in x}
    license_same = same["register"] and same["number"]
    license_clash = same["register"] and not same["number"]
    candidate = (license_same or same["email"] or same["phone"]
                 or (same["first name"] and same["last name"]))
    if not candidate:
        return None
    agrees = [k for k in ("first name", "last name", "birth date", "email", "phone") if same[k]]
    differs = [k for k in ("first name", "last name", "birth date", "email", "phone") if not same[k]]
    if license_same:
        agrees.append("license number")
    elif license_clash:
        differs.append("license number in the same register")
    contradiction = license_clash or not same["birth date"] or not same["first name"]
    enough = license_same or (same["birth date"] and (same["email"] or same["phone"]))
    return enough and not contradiction, agrees, differs, contradiction


def link(contacts, records, confirmed, everything=False):
    """Groups of contact ids that are one person, and the pairs behind them.

    everything=True also joins the pairs that wait, to show how far that would move a number.
    """
    known = {r.contact: facts(contacts[r.contact], r) for r in records}
    ids = sorted(known)
    checked = {frozenset((c["ContactA"], c["ContactB"])): c for c in confirmed}
    group = {i: {i} for i in ids}

    def union(a, b):
        if group[a] is not group[b]:
            group[a] |= group[b]
            for member in group[b]:
                group[member] = group[a]

    found = []
    for n, a in enumerate(ids):
        for b in ids[n + 1:]:
            result = compare(known[a], known[b])
            human = checked.get(frozenset((a, b)))
            if result is None and not human:
                continue
            join, agrees, differs, _ = result or (False, [], [], False)
            pair = Pair(a, b, "joined" if join else "waits", agrees, differs)
            if human:
                pair.kind, pair.by, pair.on = "confirmed", human["By"], human["On"]
            found.append(pair)
    for pair in sorted(found, key=lambda p: p.kind != "confirmed"):
        if pair.kind == "waits" and not everything:
            continue
        if pair.kind == "joined":
            # A third record must not bring two contradicting ones together.
            if any(compare(known[a], known[b]) and compare(known[a], known[b])[3]
                   for a in group[pair.a] for b in group[pair.b]):
                pair.kind = "waits"
                if not everything:
                    continue
        union(pair.a, pair.b)
    unique = {id(g): g for g in group.values()}
    return list(unique.values()), found
