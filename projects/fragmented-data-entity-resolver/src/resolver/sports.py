"""College transfer version: portal entries, new-school rosters and JUCO records for the same athletes.

Synthetic athletes, invented schools. Athlete listings are public, so nothing is masked and nothing is
tokenised here. There is no shared id, email or phone to join on: the evidence is name, sport, position,
class, home town, height and the previous school a roster lists.
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from resolver import ai
from resolver.data import true_pairs
from resolver.engine import Engine, clusters
from resolver.rules import MERGE, NO_MATCH, REVIEW, Pair

SOURCES = ("portal", "roster", "juco")
CLASSES = ["FR", "SO", "JR", "SR", "GR"]
FIELDS = ("first", "last", "sport", "position", "class", "home_town", "height", "previous_school")
NAMES = ("first", "last")
GATE = json.loads((Path(__file__).parent / "gate_sports.json").read_text())

FIRST = [
    ("Christopher", "Chris"), ("Matthew", "Matt"), ("Joshua", "Josh"), ("Nicholas", "Nick"),
    ("Cameron", "Cam"), ("Zachary", "Zach"), ("Benjamin", "Ben"), ("Samuel", "Sam"), ("Jacob", "Jake"),
    ("Dominic", "Dom"), ("Elijah", "Eli"), ("Alexander", "Alex"), ("Malik", None), ("DeShawn", None),
    ("Tyrese", None), ("Caleb", None), ("Marcus", None), ("Andre", None), ("Trey", None), ("Jalen", None),
    ("Mateo", None), ("Isaiah", None), ("Xavier", None), ("Kofi", None),
]  # fmt: skip
NICK = {n.lower(): f.lower() for f, n in FIRST if n}
LAST = [
    "Abernathy", "Brennan", "Castillo", "Doyle", "Eriksen", "Fontaine", "Gaines", "Haddad", "Ingram",
    "Jankowski", "Kowalczyk", "Lindqvist", "Marchetti", "Nakamura", "Okafor", "Pettway", "Quigley",
    "Rasmussen", "Sandoval", "Thibodeaux", "Underwood", "Vasquez", "Whitfield", "Yarbrough", "Zielinski",
]  # fmt: skip
SCHOOLS = {
    "Lakeshore State": "Lakeshore St.", "Carver Tech": "Carver Tech", "Northern Prairie": "N. Prairie",
    "Bayou Central": "Bayou Cent.", "Summit Valley State": "Summit Valley St.", "Harlan": "Harlan",
    "Coastal Piedmont": "Coastal Pied.", "Red Mesa State": "Red Mesa St.", "Fort Ellison": "Ft. Ellison",
    "Great Basin Tech": "Great Basin Tech", "Millbrook State": "Millbrook St.", "Tidewater A&T": "Tidewater A&T",
}  # fmt: skip
JUCOS = ["Copper Ridge CC", "Delta Plains CC", "Sandhill JC", "Pine Belt CC", "Mesa Verde JC"]
TOWNS = [
    "Dayton, OH", "Macon, GA", "Fresno, CA", "Tyler, TX", "Mobile, AL", "Gary, IN", "Pueblo, CO",
    "Ocala, FL", "Durham, NC", "Toledo, OH", "Tacoma, WA", "Shreveport, LA", "Peoria, IL", "Camden, NJ",
]  # fmt: skip
POSITIONS = {
    "Football": {"WR": "ATH", "RB": "ATH", "QB": "QB", "CB": "DB", "S": "DB", "LB": "LB", "EDGE": "DL", "OT": "OL"},
    "Basketball": {"PG": "G", "SG": "G", "SF": "F", "PF": "F", "C": "C"},
    "Baseball": {"RHP": "P", "LHP": "P", "SS": "INF", "2B": "INF", "OF": "OF", "C": "C"},
}

SYSTEM = (
    "Are two college athlete listings the same person? JSON only: "
    '{"verdict":"merge|no_merge|unsure","fields":["supporting fields"],"reason":"max 12 words"}. '
    "Fields: " + ", ".join(FIELDS) + ". A name and position alone are not proof. Use unsure if the card is ambiguous."
)


@dataclass
class Athlete:
    id: str
    source: str
    first: str
    last: str
    sport: str
    position: str
    cls: str
    home_town: str
    height: int
    school: str
    previous_school: str
    date: str


@dataclass
class Listing:
    """What the matcher and the review page see: the public listing itself."""

    id: str
    source: str
    mask: dict[str, str]


@dataclass
class SportsData:
    records: list[Athlete]
    entity_of: dict[str, str]
    trap_of: dict[str, str]


def _grams(s: str) -> set[str]:
    s = f"^{s}$"
    return {s[i : i + 2] for i in range(len(s) - 1)}


def similar(a: str, b: str) -> float:
    x, y = _grams(a), _grams(b)
    return round(2 * len(x & y) / (len(x) + len(y)), 3)


def norm_first(s: str) -> str:
    s = re.sub(r"[^a-z]", "", s.lower())
    return NICK.get(s, s)


def norm_last(s: str) -> str:
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii)\b\.?", "", s.lower()))


CANON = {re.sub(r"[^a-z]", "", v.lower()): k for k, v in SCHOOLS.items()}


def norm_school(s: str) -> str:
    return CANON.get(re.sub(r"[^a-z]", "", s.lower()), s)


def position_fits(sport: str, a: str, b: str) -> bool:
    wide = POSITIONS[sport]
    return a == b or wide.get(a) == b or wide.get(b) == a


def feet(h: int) -> str:
    return f"{h // 12}-{h % 12}" if h else ""


def build(seed: int = 11) -> SportsData:
    rng = random.Random(seed)
    people, used = [], set()
    for n in range(44):
        while (name := (rng.choice(FIRST), rng.choice(LAST))) in used:
            pass
        used.add(name)
        sport = rng.choices(list(POSITIONS), [5, 3, 2])[0]
        a, b = rng.sample(list(SCHOOLS), 2)
        people.append({
            "eid": f"A{n:03d}", "first": name[0], "last": name[1], "sport": sport,
            "pos": rng.choice(list(POSITIONS[sport])), "cls": rng.randrange(1, 4), "town": rng.choice(TOWNS),
            "height": rng.randrange(70, 81), "from": a, "to": b, "juco": rng.choice(JUCOS) if n % 3 == 0 else "",
            "date": f"2026-12-{rng.randrange(1, 13):02d}", "signed": n % 5 != 4, "trap": "",
        })  # fmt: skip
    traps = []
    for k in range(3):
        base = people[k]
        first = next(f for f in FIRST[12 + k :] if f != base["first"])
        traps.append({**base, "eid": f"A{44 + k:03d}", "first": first, "trap": "brothers", "signed": True,
                      "to": people[k + 5]["from"], "juco": ""})  # fmt: skip
    for k in range(4):
        base = people[12 + k]
        schools = [s for s in SCHOOLS if s not in (base["from"], base["to"])]
        traps.append({**base, "eid": f"A{47 + k:03d}", "trap": "same name", "signed": True, "juco": "",
                      "town": next(t for t in TOWNS[k:] if t != base["town"]), "from": schools[k],
                      "to": schools[k + 4], "height": base["height"] - 3, "cls": base["cls"] % 3 + 1})  # fmt: skip
    for k in range(2):
        base = people[20 + k]
        sport = next(s for s in POSITIONS if s != base["sport"])
        traps.append({**base, "eid": f"A{51 + k:03d}", "trap": "other sport", "sport": sport, "juco": "",
                      "pos": next(iter(POSITIONS[sport])), "town": TOWNS[k], "signed": True})  # fmt: skip
    ds = SportsData([], {}, {})

    def add(src: str, p: dict, **kw) -> None:
        base = {"first": p["first"][0], "last": p["last"], "sport": p["sport"], "position": p["pos"],
                "cls": CLASSES[p["cls"]], "home_town": p["town"], "height": p["height"], "school": "",
                "previous_school": "", "date": ""}  # fmt: skip
        r = Athlete(id=f"{src}-{len(ds.records):03d}", source=src, **{**base, **kw})
        ds.records.append(r)
        ds.entity_of[r.id], ds.trap_of[r.id] = p["eid"], p["trap"]

    for i, p in enumerate(people + traps):
        wide, nick = POSITIONS[p["sport"]][p["pos"]], p["first"][1]
        moved = next(q for q, w in POSITIONS[p["sport"]].items() if w != wide and q != wide)
        add("portal", p, school=p["from"], date=p["date"], height=0, home_town="" if i % 5 == 3 else p["town"],
            last=p["last"] + (" Jr." if i % 8 == 1 else ""))  # fmt: skip
        if p["signed"]:
            last = p["last"]
            if i % 7 == 2:
                j = 2 + i % (len(last) - 4)
                last = last[:j] + last[j + 1 :]
            add("roster", p, school=p["to"], first=nick if nick and i % 2 else p["first"][0], last=last,
                position=moved if i % 11 == 5 else wide if i % 4 == 0 else p["pos"], cls=CLASSES[p["cls"] + (i % 2)],
                previous_school="" if i % 4 == 1 or i % 12 == 0 else p["juco"] or SCHOOLS[p["from"]],
                home_town="" if i % 9 == 4 else p["town"])  # fmt: skip
        if p["juco"]:
            add("juco", p, school=p["juco"], first=nick or p["first"][0], cls=CLASSES[max(p["cls"] - 1, 0)],
                position=wide if i % 2 else p["pos"], height=p["height"] - (i % 4 == 3))  # fmt: skip
    return ds


def features(x: Athlete, y: Athlete) -> dict[str, float | None]:
    prev = None
    for new, old in ((x, y), (y, x)):
        if new.source == "roster" and old.source != "roster" and new.previous_school:
            listed = norm_school(new.previous_school)
            if listed == old.school:
                prev = 1.0
            elif (listed in JUCOS) == (old.source == "juco"):
                prev = 0.0
    order = {"juco": 0, "portal": 1, "roster": 2}
    early, late = sorted((x, y), key=lambda r: order[r.source])
    step = CLASSES.index(late.cls) - CLASSES.index(early.cls)
    return {
        "first": similar(norm_first(x.first), norm_first(y.first)),
        "last": similar(norm_last(x.last), norm_last(y.last)),
        "sport": float(x.sport == y.sport),
        "position": float(x.sport == y.sport and position_fits(x.sport, x.position, y.position)),
        "class": float(0 <= step <= (2 if early.source == "juco" else 1)),
        "home_town": float(x.home_town == y.home_town) if x.home_town and y.home_town else None,
        "height": float(abs(x.height - y.height) <= 1) if x.height and y.height else None,
        "previous_school": prev,
    }


WEIGHTS = {"first": 0.15, "last": 0.15, "sport": 0.05, "position": 0.1, "class": 0.05, "home_town": 0.2,
           "height": 0.1, "previous_school": 0.2}  # fmt: skip


def score(f: dict[str, float | None]) -> float:
    return round(sum(WEIGHTS[k] * (v or 0.0) for k, v in f.items()), 3)


def decide(f: dict[str, float | None]) -> tuple[str, str]:
    town, prev = f["home_town"], f["previous_school"]
    if f["last"] < 0.6:
        return NO_MATCH, "N1 different family name"
    if f["first"] < 0.6:
        return NO_MATCH, "V1 same family name, different given name (brothers)"
    if not f["sport"]:
        return NO_MATCH, "V2 same name in another sport"
    if town == 0.0 and prev != 1.0:
        return NO_MATCH, "V3 home towns differ and no school links them"
    if prev == 1.0 and f["position"] and town != 0.0:
        return MERGE, "R1 name + previous school + position"
    if town == 1.0 and f["position"] and f["height"] != 0.0:
        return MERGE, "R2 name + home town + position"
    return REVIEW, "G1 same name and sport, not enough to link"


def compare(x: Athlete, y: Athlete) -> Pair:
    a, b = sorted((x, y), key=lambda r: r.id)
    f = features(a, b)
    decision, rule = decide(f)
    return Pair(a.id, b.id, f, decision, rule, score(f))


def candidates(records: list[Athlete]) -> set[tuple[int, int]]:
    index: dict[str, list[int]] = {}
    for i, r in enumerate(records):
        last = norm_last(r.last)
        for key in {"s" + last[:3], "e" + last[-3:]}:
            index.setdefault(key, []).append(i)
    return {(i, j) for ids in index.values() for n, i in enumerate(ids) for j in ids[n + 1 :]}


def agreeing(pair: Pair) -> list[str]:
    return [k for k, v in pair.feats.items() if v is not None and (v >= 0.7 if k in NAMES else v == 1.0)]


def heuristic(pair: Pair) -> ai.Proposal:
    ag = agreeing(pair)
    against = [k for k, v in pair.feats.items() if v == 0.0]
    other_person = any(k != "position" for k in against)
    linked = "home_town" in ag or "previous_school" in ag
    verdict = "merge" if linked and len(against) <= 1 else "no_merge" if other_person and not linked else "unsure"
    reason = f"agree: {', '.join(k.replace('_', ' ') for k in ag) or 'none'}"
    if against:
        reason += f"; differ: {', '.join(k.replace('_', ' ') for k in against)}"
    return ai.Proposal(verdict, ag if verdict == "merge" else [], reason, "offline", "offline rule-based proposer")


def card(pair: Pair, x: Listing, y: Listing) -> str:
    lines = [f"{tag}: " + " | ".join(f"{k} {v}" for k, v in t.mask.items()) for tag, t in (("A", x), ("B", y))]
    for k, v in pair.feats.items():
        lines.append(f"{k}: " + ("missing" if v is None else f"{v:.2f}" if k in NAMES else "agree" if v else "differ"))
    return "\n".join(lines)


PROMPT = ai.Prompt(SYSTEM, FIELDS, card, agreeing, heuristic)


def listing(r: Athlete) -> Listing:
    shown = {"name": f"{r.first} {r.last}", "sport": r.sport, "position": r.position, "class": r.cls,
             "home town": r.home_town or "-", "height": feet(r.height) or "-", "listed at": r.school,
             "previous school": r.previous_school or "-"}  # fmt: skip
    return Listing(r.id, r.source, shown)


class SportsEngine(Engine):
    sources = SOURCES
    priority = {"roster": 0, "portal": 1, "juco": 2}
    golden_fields = ("name", "sport", "position", "class", "home town", "height")
    gate = GATE
    prompt = PROMPT

    def load(self, seed: int) -> None:
        self.ds = build(seed if seed != 7 else 11)
        self.raw = {r.id: r for r in self.ds.records}
        self.toks = {r.id: listing(r) for r in self.ds.records}
        cand = candidates(self.ds.records)
        self.n_candidates = len(cand)
        self.pairs = {}
        for i, j in cand:
            p = compare(self.ds.records[i], self.ds.records[j])
            self.pairs[(p.a, p.b)] = p
        self.truth = true_pairs(self.ds)

    def records(self) -> list[dict]:
        return [{"raw": {**asdict(r), "height": feet(r.height)}} for r in self.ds.records]

    def transfers(self) -> list[dict]:
        merges = self.merges()
        waiting: dict[str, int] = {}
        for p in self.by_decision(REVIEW):
            if (p.a, p.b) not in self.decisions:
                for i in (p.a, p.b):
                    waiting[i] = waiting.get(i, 0) + 1
        out = []
        for ids in clusters([r.id for r in self.ds.records], merges):
            rows = {s: [self.raw[i] for i in ids if self.raw[i].source == s] for s in SOURCES}
            if not rows["portal"]:
                continue
            entry, landed = rows["portal"][0], sorted({r.school for r in rows["roster"]})
            how = [p.rule if p.decision == MERGE else "approved by a reviewer"
                   for k, p in self.pairs.items() if k in merges and p.a in ids and p.b in ids]  # fmt: skip
            state = "conflict" if len(landed) > 1 else "landed" if landed else "review" if waiting.get(entry.id) else "open"
            out.append({"id": entry.id, "name": f"{entry.first} {entry.last}", "sport": entry.sport,
                        "position": entry.position, "class": entry.cls, "entered": entry.date, "from": entry.school,
                        "to": landed, "juco": [r.school for r in rows["juco"]], "state": state, "records": ids,
                        "how": sorted(set(how))})  # fmt: skip
        rank = {"conflict": 0, "landed": 1, "review": 2, "open": 3}
        return sorted(out, key=lambda t: (rank[t["state"]], t["name"]))
