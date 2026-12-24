"""The release file: one SQL file with marked sections. Handlers may also use ACK, PUBLISH and SKIP."""
import re
import sqlite3
from dataclasses import dataclass, replace
from functools import cached_property

MAX_CHARS = 20_000
MAX_STEPS = 24
MAX_CHECKS = 5
SECTIONS = ("schema", "old", "migrate", "new", "rollback")
MARK = re.compile(r"^--\s*@(\w+)[ \t]*(.*)$", re.MULTILINE)
SQL_FIRST = {"SELECT", "INSERT", "UPDATE", "DELETE", "REPLACE", "WITH"}
SCRIPT_FIRST = SQL_FIRST | {"CREATE", "ALTER", "DROP"}


class ReleaseError(ValueError):
    """The file cannot be drilled; the message tells the reader what to change."""


@dataclass(frozen=True)
class Step:
    kind: str  # sql, begin, commit, ack, publish, skip_unchanged, skip_found
    sql: str


@dataclass(frozen=True)
class Release:
    title: str
    head: str
    body: dict  # section -> raw text
    notes: dict  # section -> words after the marker
    checks: tuple  # (words, select)

    @cached_property
    def _split(self) -> dict:  # a drill asks for these hundreds of times
        return {name: [step(s) for s in statements(self.body[name])] for name in SECTIONS}

    def script(self, name: str) -> list[str]:
        return [s.sql for s in self._split[name]]

    def handler(self, name: str) -> list[Step]:
        return self._split[name]

    def with_body(self, **parts: str) -> "Release":
        return replace(self, body={**self.body, **parts})

    def text(self) -> str:
        out = [self.head.rstrip()]
        for name in SECTIONS:
            note = f"   {self.notes[name]}" if self.notes.get(name) else ""
            out.append(f"-- @{name}{note}\n{self.body[name].strip()}")
        out += [f"-- @check {words}\n{sql}" for words, sql in self.checks]
        return "\n\n".join(out) + "\n"


def bare(sql: str) -> str:
    """The statement without comments, for reading its first words."""
    return re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.DOTALL).strip()


def statements(text: str) -> list[str]:
    """Split on semicolons the way SQLite does, so quoted text and triggers survive."""
    out, start = [], 0
    for m in re.finditer(";", text):
        piece = text[start:m.end()]
        if sqlite3.complete_statement(piece):
            if bare(piece).strip("; \n\t"):
                out.append(piece.strip())
            start = m.end()
    rest = bare(text[start:])
    if rest:
        raise ReleaseError(f"A statement has no closing semicolon: {rest[:60]}")
    return out


def step(sql: str) -> Step:
    words = re.sub(r"\s+", " ", bare(sql).rstrip("; \n\t")).upper()
    fixed = {"BEGIN": "begin", "BEGIN TRANSACTION": "begin", "BEGIN IMMEDIATE": "begin", "COMMIT": "commit",
             "ACK": "ack", "PUBLISH": "publish", "SKIP IF UNCHANGED": "skip_unchanged",
             "SKIP IF FOUND": "skip_found"}
    if words in fixed:
        return Step(fixed[words], sql)
    return Step("sql", sql)


def first_word(sql: str) -> str:
    m = re.match(r"\w+", bare(sql))
    return m.group(0).upper() if m else ""


def _check_handler(name: str, steps: list[Step]) -> None:
    if len(steps) > MAX_STEPS:
        raise ReleaseError(f"@{name} has {len(steps)} statements; the drill takes at most {MAX_STEPS}.")
    kinds = [s.kind for s in steps]
    if kinds.count("ack") != 1:
        raise ReleaseError(f"@{name} needs exactly one ACK; it tells the queue the deposit is done.")
    is_open = False
    for i, s in enumerate(steps):
        if s.kind == "begin":
            if is_open:
                raise ReleaseError(f"@{name} has a BEGIN inside an open transaction.")
            is_open = True
        elif s.kind == "commit":
            if not is_open:
                raise ReleaseError(f"@{name} has a COMMIT without a BEGIN.")
            is_open = False
        elif s.kind == "sql" and first_word(s.sql) not in SQL_FIRST:
            raise ReleaseError(f"@{name} cannot run this: {bare(s.sql)[:60]}")
        elif s.kind.startswith("skip") and (i == 0 or steps[i - 1].kind != "sql"):
            raise ReleaseError(f"@{name}: SKIP must follow the statement it looks at.")
    if is_open:
        raise ReleaseError(f"@{name} never commits its transaction.")


def parse(text: str) -> Release:
    text = text.replace("\r\n", "\n")
    if "\0" in text or re.search("[\ud800-\udfff]", text):
        raise ReleaseError("The file contains a NUL or a broken character. Save it as plain text and try again.")
    if len(text) > MAX_CHARS:
        raise ReleaseError(f"The file is longer than {MAX_CHARS:,} characters.")
    marks = list(MARK.finditer(text))
    body, notes, checks, title, head_end = {}, {}, [], "Untitled release", None
    for i, m in enumerate(marks):
        name, words = m.group(1).lower(), m.group(2).strip()
        content = text[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(text)].strip()
        if name == "release":
            title = words[:80] or title
            if statements(content):
                raise ReleaseError("SQL must stand under a section such as @schema, not under @release.")
            continue
        if head_end is None:
            head_end = m.start()
        if name == "check":
            found = statements(content)
            if len(found) != 1 or first_word(found[0]) not in {"SELECT", "WITH"}:
                raise ReleaseError("@check takes one SELECT that returns a row for every violation.")
            checks.append((words[:120] or "Own requirement", found[0]))
        elif name in SECTIONS:
            if name in body:
                raise ReleaseError(f"@{name} appears twice.")
            body[name], notes[name] = content, words
        else:
            raise ReleaseError(f"Unknown section @{name}. Use @{', @'.join(SECTIONS)} or @check.")
    missing = [f"@{s}" for s in SECTIONS if s not in body]
    if missing:
        raise ReleaseError(f"Missing section: {', '.join(missing)}.")
    if len(checks) > MAX_CHECKS:
        raise ReleaseError(f"At most {MAX_CHECKS} @check sections.")
    release = Release(title, text[:head_end], body, notes, tuple(checks))
    for name in ("schema", "migrate", "rollback"):
        script = release.script(name)
        if len(script) > MAX_STEPS:
            raise ReleaseError(f"@{name} has more than {MAX_STEPS} statements.")
        for s in script:
            if first_word(s) not in SCRIPT_FIRST:
                raise ReleaseError(f"@{name} cannot run this: {bare(s)[:60]}")
    for name in ("old", "new"):
        _check_handler(name, release.handler(name))
    return release
