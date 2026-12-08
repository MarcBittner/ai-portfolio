"""Synthetic fragmented sources with an answer key. Deterministic (fixed seed)."""

from __future__ import annotations

import random
from dataclasses import dataclass

SOURCES = ("crm", "billing", "support")

FIRST = [
    ("Robert", "bob"),
    ("Elizabeth", "liz"),
    ("William", "bill"),
    ("Katherine", "kate"),
    ("James", "jim"),
    ("Margaret", "peggy"),
    ("Richard", "dick"),
    ("Jennifer", "jen"),
    ("Michael", "mike"),
    ("Patricia", "pat"),
    ("Thomas", "tom"),
    ("Susan", "sue"),
    ("Daniel", "dan"),
    ("Rebecca", "becky"),
    ("Joseph", "joe"),
    ("Deborah", "debbie"),
    ("Anthony", "tony"),
    ("Alexandra", "alex"),
    ("Steven", "steve"),
    ("Nicole", "nikki"),
    ("Priya", None),
    ("Mateo", None),
    ("Ingrid", None),
    ("Tariq", None),
    ("Hana", None),
    ("Omar", None),
    ("Chloe", None),
    ("Diego", None),
]
LAST = [
    "Alvarez",
    "Brennan",
    "Castillo",
    "Doyle",
    "Eriksen",
    "Fontaine",
    "Gupta",
    "Haddad",
    "Ishikawa",
    "Jankowski",
    "Kowalczyk",
    "Lindqvist",
    "Marchetti",
    "Nakamura",
    "Okafor",
    "Petrov",
    "Quigley",
    "Rasmussen",
    "Sandoval",
    "Thibodeaux",
    "Underwood",
    "Vasquez",
    "Whitfield",
    "Yamamoto",
    "Zielinski",
    "Abernathy",
    "Bianchi",
    "Cavanaugh",
]
STREETS = ["Maple", "Oak", "Cedar", "Pine", "Birch", "Elm", "Willow", "Lake", "Hill", "Park"]
KIND = [("Street", "St"), ("Avenue", "Ave"), ("Road", "Rd"), ("Drive", "Dr")]
CITIES = ["Portland", "Austin", "Denver", "Raleigh", "Madison", "Tucson"]
DOMAINS = ["gmail.com", "outlook.com", "yahoo.com", "proton.me"]


@dataclass
class Record:
    id: str
    source: str
    first: str
    last: str
    email: str
    phone: str
    dob: str
    address: str


@dataclass
class Dataset:
    records: list[Record]
    entity_of: dict[str, str]
    trap_of: dict[str, str]


def _typo(rng: random.Random, s: str) -> str:
    if len(s) < 5:
        return s
    i = rng.randrange(1, len(s) - 1)
    return s[:i] + s[i + 1] + s[i] + s[i + 2 :] if rng.random() < 0.5 else s[:i] + s[i + 1 :]


def _phone(rng: random.Random, digits: str, style: int) -> str:
    return [
        f"({digits[:3]}) {digits[3:6]}-{digits[6:]}",
        f"{digits[:3]}.{digits[3:6]}.{digits[6:]}",
        f"+1{digits}",
    ][style % 3]


def _dob_swapped(dob: str) -> str:
    y, m, d = dob.split("-")
    return f"{y}-{d}-{m}" if int(d) <= 12 else dob


def build(seed: int = 7) -> Dataset:
    rng = random.Random(seed)
    people = []
    used: set[tuple[str, str]] = set()
    for n in range(40):
        while True:
            first = rng.choice(FIRST)
            last = rng.choice(LAST)
            if (first[0], last) not in used:
                used.add((first[0], last))
                break
        num = rng.randrange(10, 990)
        st = rng.choice(KIND)
        people.append(
            {
                "eid": f"E{n:03d}",
                "first": first,
                "last": last,
                "email": f"{first[0].lower()}.{last.lower()}{rng.randrange(1, 99)}@{rng.choice(DOMAINS)}",
                "phone": "".join(str(rng.randrange(10)) for _ in range(3)).replace("0", "2", 1)
                + "".join(str(rng.randrange(10)) for _ in range(7)),
                "dob": f"{rng.randrange(1960, 2003)}-{rng.randrange(1, 13):02d}-{rng.randrange(1, 29):02d}",
                "street": f"{num} {rng.choice(STREETS)} {st[0]}",
                "abbr": f"{num} {rng.choice(STREETS)} {st[1]}",
                "city": rng.choice(CITIES),
                "trap": "",
            }
        )
    for p in people:
        p["abbr"] = (
            p["street"]
            .replace(" Street", " St")
            .replace(" Avenue", " Ave")
            .replace(" Road", " Rd")
            .replace(" Drive", " Dr")
        )

    traps = []
    for k in range(4):
        base = people[k]
        sib = dict(base)
        sib.update(
            eid=f"E{40 + k:03d}",
            first=rng.choice(FIRST),
            trap="household",
            email=f"{base['last'].lower()}.family{k}@{base['email'].split('@')[1]}",
            dob=f"{rng.randrange(1960, 2003)}-{rng.randrange(1, 13):02d}-{rng.randrange(1, 29):02d}",
        )
        if sib["first"] == base["first"]:
            sib["first"] = ("Quentin", None)
        traps.append(sib)
    for k in range(2):
        base = people[10 + k]
        tw = dict(base)
        tw.update(
            eid=f"E{44 + k:03d}",
            first=("Yusuf", None) if k else ("Marcus", None),
            trap="twin",
            email=f"{'y' if k else 'm'}.{base['last'].lower()}{k}@{base['email'].split('@')[1]}",
        )
        traps.append(tw)
    for k in range(3):
        base = people[20 + k]
        ns = dict(base)
        ns.update(
            eid=f"E{46 + k:03d}",
            trap="namesake",
            email=f"{base['email'].split('@')[0]}x@{rng.choice(DOMAINS)}",
            phone="".join(str(rng.randrange(10)) for _ in range(10)),
            dob=f"{rng.randrange(1960, 2003)}-{rng.randrange(1, 13):02d}-{rng.randrange(1, 29):02d}",
            street=f"{rng.randrange(10, 990)} {rng.choice(STREETS)} Street",
            city=rng.choice(CITIES),
        )
        ns["abbr"] = ns["street"].replace(" Street", " St")
        traps.append(ns)
    people += traps

    recs: list[Record] = []
    entity_of: dict[str, str] = {}
    trap_of: dict[str, str] = {}

    def add(src: str, p: dict, **kw) -> None:
        r = Record(
            id=f"{src[:3]}-{len(recs):03d}",
            source=src,
            first=kw.get("first", p["first"][0]),
            last=kw.get("last", p["last"]),
            email=kw.get("email", p["email"]),
            phone=kw.get("phone", p["phone"]),
            dob=kw.get("dob", p["dob"]),
            address=kw.get("address", f"{p['street']}, {p['city']}"),
        )
        recs.append(r)
        entity_of[r.id] = p["eid"]
        trap_of[r.id] = p["trap"]

    for i, p in enumerate(people):
        nick = p["first"][1]
        present = (
            ["crm", "billing", "support"]
            if i % 3
            else ["crm", "support"]
            if i % 2
            else ["billing", "support"]
        )
        for src in present:
            kw: dict = {}
            if src == "crm":
                kw = {}
            elif src == "billing":
                kw["address"] = f"{p['abbr']}, {p['city']}"
                kw["phone"] = _phone(rng, p["phone"], i)
                if i % 4 == 0:
                    kw["last"] = _typo(rng, p["last"])
                if i % 7 == 0:
                    kw["dob"] = _dob_swapped(p["dob"])
                if i % 5 == 0:
                    kw["email"] = ""
            else:
                kw["first"] = nick.capitalize() if nick and i % 2 == 0 else p["first"][0]
                kw["dob"] = ""
                kw["address"] = ""
                kw["phone"] = _phone(rng, p["phone"], i + 1) if i % 3 else ""
                if i % 6 == 0:
                    kw["email"] = p["email"].replace("@", "+help@")
                if i % 9 == 0:
                    kw["last"] = _typo(rng, p["last"])
            add(src, p, **kw)
        if i in (3, 8, 17, 25):
            add("billing", p, address=f"{p['abbr']}, {p['city']}", phone=_phone(rng, p["phone"], 2))
    rng.shuffle(recs)
    return Dataset(recs, entity_of, trap_of)


def true_pairs(ds: Dataset) -> set[tuple[str, str]]:
    by: dict[str, list[str]] = {}
    for r in ds.records:
        by.setdefault(ds.entity_of[r.id], []).append(r.id)
    out = set()
    for ids in by.values():
        ids = sorted(ids)
        out |= {(a, b) for i, a in enumerate(ids) for b in ids[i + 1 :]}
    return out
