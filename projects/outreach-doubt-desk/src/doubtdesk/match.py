"""Which records are the same company: for sure, or only maybe."""

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import lru_cache

SHARED_MAIL = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com", "icloud.com",
               "me.com", "aol.com", "gmx.com", "gmx.de", "web.de", "proton.me", "protonmail.com", "qq.com", "163.com"}
TWO_PART = {"co", "com", "org", "net", "ac", "gov", "edu"}
FORMS = {"inc", "llc", "ltd", "limited", "gmbh", "corp", "corporation", "co", "company", "plc", "sa", "ag", "bv", "group",
         "holding", "holdings", "the"}
LIKE = 0.88


@dataclass
class Record:
    system: str
    id: str
    name: str
    domain: str
    row: dict
    ref: str = ""
    group: int = 0
    sure: int = 0  # the group before anybody answered a question
    joined: str = ""

    @property
    def key(self) -> str:
        return f"{self.system}:{self.id}"


@dataclass
class Doubt:
    a: Record
    b: Record
    reason: str
    groups: tuple[int, int] = (0, 0)


@dataclass
class Matching:
    records: list[Record]
    groups: dict[int, list[Record]] = field(default_factory=dict)
    doubts: list[Doubt] = field(default_factory=list)


class Union:
    def __init__(self, n):
        self.up = list(range(n))

    def find(self, i):
        while self.up[i] != i:
            self.up[i] = self.up[self.up[i]]
            i = self.up[i]
        return i

    def join(self, i, j):
        a, b = sorted((self.find(i), self.find(j)))
        self.up[b] = a


def company_domain(text: str) -> str:
    """The part of a web or mail address that one company owns, or nothing for a shared mail provider."""
    host = re.sub(r"^[a-z]+://", "", text.strip().lower()).split("/")[0].split("@")[-1].split(":")[0].strip(".")
    parts = host.split(".")
    if len(parts) < 2 or not all(parts):
        return ""
    keep = 3 if len(parts) > 2 and len(parts[-1]) == 2 and parts[-2] in TWO_PART else 2
    got = ".".join(parts[-keep:])
    return "" if got in SHARED_MAIL else got


@lru_cache(4096)
def plain_name(name: str) -> str:
    words = re.sub(r"[^\w\s]", " ", name.casefold()).split()
    return " ".join(w for w in words if w not in FORMS) or " ".join(words)


def names_alike(a: str, b: str) -> str:
    a, b = plain_name(a), plain_name(b)
    if not a or not b:
        return ""
    if a == b:
        return "same name, no shared domain"
    short, long = sorted((a, b), key=len)
    if len(short) >= 4 and long.startswith(short):
        return "one name begins with the other, no shared domain"
    close = len(short) >= 4 and a[0] == b[0] and 2 * len(short) / (len(a) + len(b)) >= LIKE
    if close and SequenceMatcher(None, a, b).ratio() >= LIKE:
        return "names differ by a few letters, no shared domain"
    return ""


def match(records: list[Record], answers: list) -> Matching:
    n = len(records)
    u, at = Union(n), {r.key: i for i, r in enumerate(records)}
    by_domain, weak = {}, []
    for i, r in enumerate(records):
        if r.domain:
            j = by_domain.setdefault(r.domain, i)
            u.join(i, j)
            r.joined = f"Domain {r.domain}"
        if r.system == "sent" and f"messages:{r.id}" in at:
            u.join(i, at[f"messages:{r.id}"])
    for i, r in enumerate(records):
        j = at.get(f"crm:{r.ref}") if r.ref else None
        if j is None or u.find(i) == u.find(j):
            continue
        if names_alike(r.name, records[j].name):
            u.join(i, j)
            r.joined = f"CRM id {r.ref} and a similar name"
        else:
            weak.append((i, j))
    for i, r in enumerate(records):
        r.sure = u.find(i)
    for a in answers:
        if a.same and a.a in at and a.b in at:
            u.join(at[a.a], at[a.b])
    groups: dict[int, list[Record]] = {}
    for i, r in enumerate(records):
        r.group = u.find(i)
        groups.setdefault(r.group, []).append(r)
    apart = {frozenset((records[at[a.a]].group, records[at[a.b]].group))
             for a in answers if not a.same and a.a in at and a.b in at}
    found: dict[frozenset, Doubt] = {}

    def add(a: Record, b: Record, reason: str):
        pair = frozenset((a.group, b.group))
        if len(pair) == 2 and pair not in apart and pair not in found:
            found[pair] = Doubt(a, b, reason, (a.group, b.group))

    for i, j in weak:
        add(records[j], records[i], f"{records[i].id} carries the CRM id {records[i].ref}, but name and domain differ")
    firsts = [(g, {plain_name(r.name): r for r in reversed(rs) if r.name}) for g, rs in groups.items()]
    for x, (_, left) in enumerate(firsts):
        for _, right in firsts[x + 1:]:
            hit = next(((a, b, why) for a in left.values() for b in right.values()
                        if (why := names_alike(a.name, b.name))), None)
            if hit:
                add(*hit)
    return Matching(records, groups, list(found.values()))
