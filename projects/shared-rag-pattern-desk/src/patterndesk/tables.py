"""The six tables a visitor can edit. Every fault is reported with table and line, never as a stack trace."""

import csv
import io
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .lookup import terms

PARTS = {
    "rights": ["on", "off"],
    "versions": ["current", "all"],
    "passage": ["paragraph", "whole"],
    "words": ["none", "merged", "own"],
    "floor": ["20", "35", "50"],
}
SAME_VALUES = PARTS | {"words": ["none", "merged"]}
COLUMNS = {
    "teams": ["team", *PARTS, "move_hours", "week_hours"],
    "documents": ["team", "id", "title", "status", "readers", "text"],
    "questions": ["team", "question", "reader", "expect", "answer_contains", "must_pass"],
    "words": ["team", "word", "means"],
    "changes": ["week", "team", "part", "fault", "hours"],
    "work": ["team", "item", "hours", "customer_date"],
}
MAX_ROWS = {"teams": 8, "documents": 120, "questions": 120, "words": 200, "changes": 200, "work": 60}
WEEKS = 12
MAX_PASSAGES = 400


class TableError(ValueError):
    def __init__(self, table: str, line: int, message: str):
        super().__init__(message)
        self.table, self.line, self.message = table, line, message


@dataclass(frozen=True)
class Document:
    team: str
    id: str
    title: str
    status: str
    readers: str
    text: str


@dataclass(frozen=True)
class Question:
    n: int
    team: str
    text: str
    reader: str
    expect: str | None
    contains: str
    must: bool


@dataclass(frozen=True)
class Change:
    week: int
    team: str
    part: str
    fault: str
    hours: float


@dataclass
class Team:
    name: str
    settings: dict[str, str]
    move_hours: float
    week_hours: float
    documents: list[Document] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    words: dict[str, list[str]] = field(default_factory=dict)
    work: list[tuple[str, float, bool]] = field(default_factory=list)
    memo: dict = field(default_factory=dict)


@dataclass
class Data:
    teams: dict[str, Team]
    changes: list[Change]
    merged_words: dict[str, list[str]]
    deadline: float | None = None


@lru_cache(maxsize=1)
def sample_tables() -> dict[str, str]:
    folder = Path(__file__).parent / "sample"
    return {name: (folder / f"{name}.csv").read_text("utf8") for name in COLUMNS}


def _rows(table: str, text: str):
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")), strict=True)
    want = COLUMNS[table]
    try:
        head = [h.strip().lower() for h in next(reader, [])]
        if missing := [c for c in want if c not in head]:
            raise TableError(table, 1, f"The first line must name these columns: {', '.join(want)}. "
                                       f"Missing: {', '.join(missing)}.")
        count = 0
        for cells in reader:
            if not any(c.strip() for c in cells):
                continue
            count += 1
            if count > MAX_ROWS[table]:
                raise TableError(table, reader.line_num, f"At most {MAX_ROWS[table]} rows fit in this table.")
            if len(cells) != len(head):
                raise TableError(table, reader.line_num, f"This line has {len(cells)} cells, the first line has "
                                 f"{len(head)}. Put a text that holds a comma between double quotes.")
            yield reader.line_num, dict(zip(head, (c.strip() for c in cells), strict=True))
    except csv.Error as e:
        raise TableError(table, reader.line_num, f"This line cannot be read as CSV: {e}.") from None


def _one_of(table, line, column, value, allowed):
    if value.lower() not in allowed:
        raise TableError(table, line, f'"{value[:40]}" in {column} must be one of: {", ".join(allowed)}.')
    return value.lower()


def _number(table, line, column, value, low, high):
    try:
        n = float(value)
    except ValueError:
        n = float("nan")
    if not low <= n <= high:
        raise TableError(table, line, f'"{value[:40]}" in {column} must be a number from {low} to {high}.')
    return int(n) if n == int(n) else n


def _text(table, line, column, value, limit):
    if not value:
        raise TableError(table, line, f"{column} is empty.")
    if len(value) > limit:
        raise TableError(table, line, f"{column} is longer than {limit} characters.")
    return value


def load(tables: dict[str, str]) -> Data:
    teams: dict[str, Team] = {}

    def team_of(table, line, name):
        if name not in teams:
            raise TableError(table, line, f'"{name[:40]}" is not in the teams table.')
        return teams[name]

    for line, r in _rows("teams", tables["teams"]):
        name = _text("teams", line, "team", r["team"], 40)
        if name in teams:
            raise TableError("teams", line, f'"{name}" is listed twice.')
        settings = {p: _one_of("teams", line, p, r[p], allowed) for p, allowed in PARTS.items()}
        teams[name] = Team(name, settings, _number("teams", line, "move_hours", r["move_hours"], 0, 400),
                           _number("teams", line, "week_hours", r["week_hours"], 1, 80))
    if len(teams) < 2:
        raise TableError("teams", 1, "At least two teams are needed to decide what they share.")

    seen, passages = set(), 0
    for line, r in _rows("documents", tables["documents"]):
        team = team_of("documents", line, r["team"])
        doc = Document(team.name, _text("documents", line, "id", r["id"], 40),
                       _text("documents", line, "title", r["title"], 120),
                       _one_of("documents", line, "status", r["status"], ["current", "replaced"]),
                       _text("documents", line, "readers", r["readers"], 120),
                       _text("documents", line, "text", r["text"], 4000))
        if (team.name, doc.id) in seen:
            raise TableError("documents", line, f'{team.name} has two pages with the id "{doc.id}".')
        seen.add((team.name, doc.id))
        passages += 1 + doc.text.count("//")
        if passages > MAX_PASSAGES:
            raise TableError("documents", line, f"At most {MAX_PASSAGES} passages fit. A passage ends at //.")
        team.documents.append(doc)

    for n, (line, r) in enumerate(_rows("questions", tables["questions"]), 1):
        team = team_of("questions", line, r["team"])
        expect = _text("questions", line, "expect", r["expect"], 40)
        if expect.lower() == "none":
            expect = None
        elif (team.name, expect) not in seen:
            raise TableError("questions", line, f'{team.name} has no page "{expect}". Write none when the right '
                                                "answer is to say it does not know.")
        team.questions.append(Question(n, team.name, _text("questions", line, "question", r["question"], 300),
                                       _text("questions", line, "reader", r["reader"], 40), expect,
                                       r["answer_contains"][:200],
                                       _one_of("questions", line, "must_pass", r["must_pass"], ["yes", "no"]) == "yes"))
    for t in teams.values():
        if not t.questions:
            raise TableError("questions", 1, f"{t.name} has no test question, so nothing can be said about it.")

    merged: dict[str, list[str]] = {}
    for line, r in _rows("words", tables["words"]):
        team = team_of("words", line, r["team"])
        word = _text("words", line, "word", r["word"], 40).lower()
        if len(terms(word)) != 1:
            raise TableError("words", line, f'"{word}" must be one word, and not a common one such as "the".')
        means = _text("words", line, "means", r["means"], 80).lower()
        team.words.setdefault(word, []).append(means)
        merged.setdefault(word, []).append(means)

    changes = [
        Change(_number("changes", line, "week", r["week"], 1, WEEKS), team_of("changes", line, r["team"]).name,
               _one_of("changes", line, "part", r["part"], list(PARTS)),
               _text("changes", line, "fault", r["fault"], 160),
               _number("changes", line, "hours", r["hours"], 0, 200))
        for line, r in _rows("changes", tables["changes"])
    ]
    if any(c.week != int(c.week) for c in changes):
        raise TableError("changes", 1, "week must be a whole number.")
    for line, r in _rows("work", tables["work"]):
        team_of("work", line, r["team"]).work.append(
            (_text("work", line, "item", r["item"], 120), _number("work", line, "hours", r["hours"], 0, 80),
             _one_of("work", line, "customer_date", r["customer_date"], ["yes", "no"]) == "yes"))
    return Data(teams, changes, merged)
