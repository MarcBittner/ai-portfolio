"""Parser for the text that PostgreSQL's test_decoding plugin writes for each change."""

from dataclasses import dataclass, field


class Unchanged:
    """A long value that the UPDATE did not touch. The log does not contain it."""


UNCHANGED = Unchanged()
Row = dict[str, str | None | Unchanged]


@dataclass
class Change:
    table: str
    kind: str
    new: Row = field(default_factory=dict)
    old: Row = field(default_factory=dict)
    more: list[str] = field(default_factory=list)  # the other tables of one TRUNCATE


def _name(s: str, i: int) -> tuple[str, int]:
    if s[i] == '"':
        j = i + 1
        while True:
            j = s.index('"', j)
            if s[j + 1 : j + 2] != '"':
                return s[i + 1 : j].replace('""', '"'), j + 1
            j += 2
    j = i
    while j < len(s) and (s[j].isalnum() or s[j] in "_$"):
        j += 1
    return s[i:j], j


def _columns(s: str, i: int) -> tuple[Row, int]:
    row: Row = {}
    while i < len(s) and not s.startswith("new-tuple:", i):
        name, i = _name(s, i)
        depth = 0
        while True:  # the type, such as [numeric] or [integer[]]
            depth += {"[": 1, "]": -1}.get(s[i], 0)
            i += 1
            if not depth:
                break
        i += 1
        if s.startswith("'", i):
            j = i + 1
            while True:
                j = s.index("'", j)
                if s[j + 1 : j + 2] != "'":
                    break
                j += 2
            row[name], i = s[i + 1 : j].replace("''", "'"), j + 1
        else:
            j = s.find(" ", i)
            j = len(s) if j < 0 else j
            word = s[i:j]
            row[name], i = {"null": None, "unchanged-toast-datum": UNCHANGED}.get(word, word), j
        i += 1
    return row, i


def parse(line: str) -> Change | None:
    """One change, or None for BEGIN and COMMIT."""
    if not line.startswith("table "):
        return None
    schema, i = _name(line, 6)
    table, i = _name(line, i + 1)
    if schema != "public":
        return None
    more = []
    while line.startswith(", ", i):
        _, i = _name(line, i + 2)
        name, i = _name(line, i + 1)
        more.append(name)
    j = line.index(":", i + 2)
    change = Change(table, line[i + 2 : j], more=more)
    i = j + 2
    if change.kind == "TRUNCATE" or line.startswith("(no-tuple-data)", i):
        return change
    if line.startswith("old-key: ", i):
        change.old, i = _columns(line, i + 9)
        change.new, i = _columns(line, i + 11)
    elif change.kind == "DELETE":
        change.old, i = _columns(line, i)
    else:
        change.new, i = _columns(line, i)
    return change
