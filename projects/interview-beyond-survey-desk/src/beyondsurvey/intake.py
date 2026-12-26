"""Turns three tables into interviews, and says in plain words which line is wrong."""
from __future__ import annotations

import csv
import io
import math
from collections import defaultdict
from dataclasses import dataclass, field

from .coder import INTERVIEWER, RESPONDENT, Found, Reason, compile_book, norm, read_interview
from .ledger import FIRST, SECOND, Row

MAX_TURNS, MAX_TEXT, MAX_GROUPS, MAX_LEVELS = 80_000, 4_000, 8, 12
BASE = ("respondent", "panel", "order", "weight")


class DataError(ValueError):
    pass


@dataclass
class Interview:
    key: str
    person: dict
    topic: str
    position: int
    turns: list[tuple[int, str, str]] = field(default_factory=list)
    ticked: set[str] = field(default_factory=set)


@dataclass
class Study:
    interviews: list[Interview]
    columns: dict[str, list[str]]  # group column -> its levels
    topics: list[str]
    left_out: int  # interviews without a survey answer for the topic
    talks: list[Interview]  # those too, because the interviewer may have named a reason in one


def table(name: str, text: str, need: tuple[str, ...]) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff").strip()), strict=True)
    try:
        head = [(h or "").strip().lower() for h in reader.fieldnames or []]
        missing = [c for c in need if c not in head]
        if missing:
            raise DataError(f"{name}: the first line needs the column {missing[0]}")
        if len(set(head)) != len(head):
            raise DataError(f"{name}: two columns have the same name")
        reader.fieldnames = head
        out = []
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise DataError(f"{name}, line {reader.line_num}: the number of values does not match the first line. "
                                "Put text that holds a comma in double quotes")
            out.append({k: v.strip() for k, v in row.items()} | {"_line": reader.line_num})
    except csv.Error as e:
        raise DataError(f"{name}, line {reader.line_num}: this is not a readable CSV ({e})") from None
    if not out:
        raise DataError(f"{name}: there are no rows under the first line")
    return out


def _whole(name, row, column):
    try:
        return int(row[column])
    except ValueError:
        raise DataError(f"{name}, line {row['_line']}: {column} must be a whole number") from None


def from_files(respondents: str, survey: str, turns: str, book: list[Reason]) -> Study:
    who, seen = [], set()
    for r in table("Respondents", respondents, BASE):
        at = f"Respondents, line {r['_line']}"
        if not r["respondent"] or r["respondent"] in seen:
            raise DataError(f"{at}: the respondent is empty or was there before")
        seen.add(r["respondent"])
        if r["order"] not in (FIRST, SECOND):
            raise DataError(f"{at}: order must be {FIRST} or {SECOND}")
        if not r["panel"]:
            raise DataError(f"{at}: the panel is empty")
        try:
            weight = float(r["weight"])
        except ValueError:
            weight = -1
        if not (math.isfinite(weight) and 0 < weight <= 1e6):
            raise DataError(f"{at}: weight must be a number above 0")
        who.append({k: v for k, v in r.items() if k != "_line"} | {"weight": weight})
    if len({r["panel"] for r in who}) > 6:
        raise DataError("Respondents: more than 6 panels. Is the panel column the right one?")

    known = {r.id for r in book}
    ticks = []
    for r in table("Survey answers", survey, ("respondent", "topic", "ticked")):
        marks = [t.strip() for t in r["ticked"].split(";") if t.strip()]
        strange = [t for t in marks if t not in known]
        if strange:
            raise DataError(f"Survey answers, line {r['_line']}: {strange[0]!r} is not a short name in the codebook")
        ticks.append({**r, "marks": marks})

    said, order = [], {}
    for r in table("Interview turns", turns, ("respondent", "topic", "position", "turn", "speaker", "text")):
        at = f"Interview turns, line {r['_line']}"
        if r["speaker"] not in (INTERVIEWER, RESPONDENT):
            raise DataError(f"{at}: speaker must be {INTERVIEWER} or {RESPONDENT}")
        if r["respondent"] not in seen:
            raise DataError(f"{at}: respondent {r['respondent']!r} is not in the respondents file")
        if len(r["text"]) > MAX_TEXT:
            raise DataError(f"{at}: a turn may have at most {MAX_TEXT} characters")
        r["position"], r["turn"] = _whole("Interview turns", r, "position"), _whole("Interview turns", r, "turn")
        key = (r["respondent"], r["topic"], r["turn"])
        if key in order:
            raise DataError(f"{at}: this turn number was there before in the same interview (line {order[key]})")
        order[key] = r["_line"]
        said.append(r)
    if len(said) > MAX_TURNS:
        raise DataError(f"Interview turns: more than {MAX_TURNS:,} turns")
    return assemble(who, ticks, said)


def assemble(who: list[dict], survey: list[dict], turns: list[dict]) -> Study:
    people = {r["respondent"]: r for r in who}
    made: dict[tuple, Interview] = {}
    for t in turns:
        k = (t["respondent"], t["topic"])
        if k not in made:
            made[k] = Interview(f"{k[0]} / {k[1]}", people[k[0]], k[1], t["position"])
        made[k].turns.append((t["turn"], t["speaker"], t["text"]))
    answered = set()
    for s in survey:
        k = (s["respondent"], s["topic"])
        if k in made:
            answered.add(k)
            made[k].ticked |= set(s["marks"])
    if not answered:
        raise DataError("No interview has a survey answer for the same respondent and topic")
    talks = sorted(made.values(), key=lambda i: (i.person["respondent"], i.position))
    for i in talks:
        i.turns.sort()
    kept = [i for i in talks if (i.person["respondent"], i.topic) in answered]
    extra = [c for c in who[0] if c not in BASE]
    levels = {c: sorted({r[c] for r in who if r[c]}) for c in extra}
    columns = {c: v for c, v in levels.items() if 2 <= len(v) <= MAX_LEVELS}
    return Study(kept, dict(list(columns.items())[:MAX_GROUPS]), sorted({i.topic for i in kept}), len(made) - len(kept),
                 talks)


@dataclass(frozen=True)
class Change:
    """One correction by the reader."""
    interview: str
    reason: str
    action: str  # add, remove or prompted
    turn: int = 0


def code(study: Study, book: list[Reason], changes: list[Change] = (), base=None) -> dict[str, dict[str, Found]]:
    """With a base, only the interviews that a change names are read again."""
    patterns, named, said, last, out = compile_book(book), set(), set(), None, dict(base or {})
    by_key = defaultdict(list)
    for c in changes:
        by_key[c.interview].append(c)
    again = {i.person["respondent"] for i in study.talks if i.key in by_key}
    for i in study.talks:
        if base is not None and i.person["respondent"] not in again:
            continue
        if i.person["respondent"] != last:
            named, said, last = set(), set(), i.person["respondent"]
        out[i.key] = read_interview(i.turns, book, named, patterns, by_key.get(i.key, ()), said)
    return out


def rows(study: Study, coded: dict[str, dict[str, Found]], book: list[Reason]) -> list[Row]:
    patterns, out = compile_book(book), []
    for i in study.interviews:
        asked = [t for t in i.turns if t[1] == INTERVIEWER]
        open_ones = sum(not any(p.search(norm(t[2])) for p in patterns.values()) for t in asked[1:])
        out.append(Row(i.person["respondent"], i.person["panel"], i.person["order"], i.person["weight"], i.topic,
                       {c: i.person[c] for c in study.columns}, i.ticked,
                       {k: f.origin for k, f in coded[i.key].items()}, open_ones,
                       sum(len(t[2].split()) for t in i.turns if t[1] == RESPONDENT)))
    return out
