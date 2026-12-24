"""Reads the per-person results table and the observation sheet."""
import csv
import io
from dataclasses import dataclass, field

CONDITIONS = ("took_course", "skill_check", "working_tool", "clear_guidance", "enough_time", "goal_counts_it")
REQUIRED = ("person", "opportunities", "correct")
MAX_PEOPLE = 2_000
WORDS = {"yes": True, "y": True, "true": True, "1": True, "pass": True,
         "no": False, "n": False, "false": False, "0": False, "fail": False, "": None}


class BadTable(ValueError):
    pass


@dataclass
class Person:
    person: str
    opportunities: int
    correct: int
    has: dict[str, bool | None] = field(default_factory=dict)
    new: bool | None = None

    @property
    def rate(self) -> float:
        return self.correct / self.opportunities


def _rows(text: str) -> list[tuple[int, list[str]]]:
    text = text.lstrip("\ufeff")
    first = text.lstrip().split("\n", 1)[0]
    delimiter = max(",;\t", key=first.count)
    try:
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
        return [(reader.line_num, [c.strip() for c in r]) for r in reader if any(c.strip() for c in r)]
    except csv.Error as e:
        raise BadTable(f"The table cannot be read: {e}") from e


def _whole(value: str, name: str, line: int) -> int:
    if not (value.isascii() and value.isdigit() and len(value) < 8):
        raise BadTable(f"line {line}: {name} must be a whole number, found '{value[:20]}'")
    return int(value)


def _yes_no(value: str, name: str, line: int, place: str = "line") -> bool | None:
    try:
        return WORDS[value.lower()]
    except KeyError:
        raise BadTable(f"{place} {line}: {name} must be yes or no, found '{value[:20]}'") from None


def parse(text: str) -> list[Person]:
    rows = _rows(text)
    if not rows:
        raise BadTable("The table is empty")
    names = [c.lower().replace(" ", "_") for c in rows[0][1]]
    for need in REQUIRED:
        if need not in names:
            raise BadTable(f"The table needs a column named {need}")
    known = (*REQUIRED, "tenure_months", *CONDITIONS)
    for name in names:
        if name not in known:
            raise BadTable(f"Column '{name[:30]}' is not known. Use: {', '.join(known)}")
        if names.count(name) > 1:
            raise BadTable(f"Column {name} is there twice")
    if len(rows) == 1:
        raise BadTable("The table has no people in it")
    if len(rows) - 1 > MAX_PEOPLE:
        raise BadTable(f"The table has more than {MAX_PEOPLE} people")
    people, seen = [], set()
    for line, cells in rows[1:]:
        if len(cells) != len(names):
            raise BadTable(f"line {line}: {len(cells)} values for {len(names)} columns")
        r = dict(zip(names, cells, strict=True))
        who = r["person"]
        if not who or len(who) > 40:
            raise BadTable(f"line {line}: person must have 1 to 40 characters")
        if who in seen:
            raise BadTable(f"line {line}: {who} is there twice")
        seen.add(who)
        tries, right = (_whole(r[c], c, line) for c in ("opportunities", "correct"))
        if tries < 1 or right > tries:
            raise BadTable(f"line {line}: correct must be between 0 and opportunities, and opportunities at least 1")
        months = r.get("tenure_months", "")
        people.append(Person(who, tries, right, {c: _yes_no(r[c], c, line) for c in CONDITIONS if c in r},
                             _whole(months, "tenure_months", line) < 6 if months else None))
    return people


def add_checks(text: str, sheet: str) -> str:
    """Writes an observation sheet (person, yes or no) into the skill_check column."""
    people = {p.person for p in parse(text)}
    results: dict[str, str] = {}
    for line, cells in _rows(sheet):
        if [c.lower() for c in cells] in (["person", "skill_check"], ["person", "can do it"]):
            continue
        if len(cells) != 2:
            raise BadTable(f"sheet line {line}: write one person and yes or no")
        if cells[0] not in people:
            raise BadTable(f"sheet line {line}: {cells[0][:40]} is not in the results table")
        if cells[0] in results:
            raise BadTable(f"sheet line {line}: {cells[0]} is there twice")
        value = _yes_no(cells[1], "the result", line, "sheet line")
        if value is None:
            raise BadTable(f"sheet line {line}: the result for {cells[0]} is blank")
        results[cells[0]] = "yes" if value else "no"
    if not results:
        raise BadTable("The sheet has no results in it")
    rows = [r for _, r in _rows(text)]
    names = [c.lower().replace(" ", "_") for c in rows[0]]
    if "skill_check" not in names:
        names.append("skill_check")
        rows = [r + [""] for r in rows]
    at, who = names.index("skill_check"), names.index("person")
    for r in rows[1:]:
        r[at] = results.get(r[who], r[at])
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([names, *rows[1:]])
    return out.getvalue()
