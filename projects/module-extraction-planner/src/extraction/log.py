"""Reads a PostgreSQL server log (log_statement = 'all') whose statements carry Rails query log tags."""
import re
from dataclasses import dataclass, field
from datetime import datetime

from .errors import InputError
from .sql import Sql, read_sql, split_statements

LINE = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?:\.\d{1,6})?)(?: [A-Z+\-\d:]+)? \[(\d+)\][^\n]{0,200}?"
                  r"\b(LOG|ERROR|FATAL|PANIC|WARNING|NOTICE|INFO|DEBUG|DETAIL|HINT|CONTEXT|STATEMENT):\s+(.*)$")
STATEMENT = re.compile(r"^(?:duration: [\d.]+ ms\s+)?(?:statement|execute [^:]*):\s*(.*)$", re.DOTALL)
COMMENT = re.compile(r"/\*(.*?)\*/", re.DOTALL)
TAG = re.compile(r"([a-z_]+)\s*(?::\s*([^,]+)|=\s*'([^']*)')")
CONTROL = re.compile(r"(?:BEGIN|START|COMMIT|END|ROLLBACK|ABORT)\b", re.IGNORECASE)
PAUSE = 0.5  # Without a request_id tag, a longer silence in one process means a new request.
EXPECTED = ("No PostgreSQL statement found. Expected lines such as: "
            "2026-03-02 09:14:07.112 UTC [2211] LOG:  statement: UPDATE policies SET ... /*job:RenewalJob,pack:policies*/")


@dataclass
class Statement:
    sql: Sql
    entry: str
    pack: str
    run: int


@dataclass
class Transaction:
    statements: list[Statement] = field(default_factory=list)

    @property
    def entry(self) -> str:
        return next((s.entry for s in self.statements if s.entry), "")

    @property
    def pack(self) -> str:
        """The module that owns the controller or job. After a cut its code runs on that module's side."""
        return next((s.pack for s in self.statements if s.pack), "")


@dataclass
class ParsedLog:
    transactions: list[Transaction]
    warnings: list[str]
    statements: int
    first: datetime
    last: datetime


@dataclass
class Session:
    open: list | None = None
    marks: list[tuple[str, int]] = field(default_factory=list)
    failed: bool = False
    alone: bool = False
    request: tuple[str, str] = ("", "")
    seen: datetime | None = None
    run: int = 0


def tags(text: str) -> tuple[str, str, str]:
    found = {k: (a or b).strip() for body in COMMENT.findall(text) for k, a, b in TAG.findall(body)}
    entry = found.get("job", "")
    if not entry and found.get("controller"):
        entry = f"{found['controller']}#{found.get('action', '?')}"
    return entry[:120], found.get("pack", "")[:120], found.get("request_id", "")


def events(text: str):
    current = None
    for raw in text.splitlines():
        m = LINE.match(raw)
        if m:
            if current:
                yield current
            current = [m[1], int(m[2]), m[3], m[4]]
        elif current:
            current[3] += "\n" + raw
    if current:
        yield current


class Reader:
    def __init__(self) -> None:
        self.done: list[Transaction] = []
        self.sessions: dict[int, Session] = {}
        self.runs = self.statements = self.headless = 0

    def message(self, pid: int, at: datetime, text: str, before_run: bool) -> None:
        s = self.sessions.setdefault(pid, Session())
        s.alone = False
        parts, tagged = split_statements(text), tags(text)
        # PostgreSQL runs a message of several statements as one transaction, unless it brings its own.
        wrap = len(parts) > 1 and s.open is None and not any(CONTROL.match(p) for p in parts)
        if wrap:
            s.open, s.marks, s.failed = [], [], False
        for part in parts:
            self.statement(s, at, part, tagged, before_run)
        if wrap:
            self.end(s, keep=True)
            s.alone = before_run

    def statement(self, s: Session, at: datetime, text: str, tagged: tuple[str, str, str], before_run: bool) -> None:
        words = [w.upper() for w in re.findall(r"[\w.]+", text)[:5]]
        first = words[0] if words else ""
        if first in ("BEGIN", "START"):
            s.open, s.marks, s.failed = [], [], False
        elif first in ("COMMIT", "END"):
            self.end(s, keep=not s.failed)
        elif first in ("ROLLBACK", "ABORT") and "TO" not in words:
            self.end(s, keep=False)
        elif first == "ROLLBACK":
            name = words[-1] if words[-1] != "SAVEPOINT" else ""
            while s.marks and s.marks[-1][0] != name:
                s.marks.pop()
            if s.marks and s.open is not None:
                del s.open[s.marks[-1][1]:]
                s.failed = False
        elif first == "SAVEPOINT" and s.open is not None:
            s.marks.append((words[1] if len(words) > 1 else "", len(s.open)))
        elif first not in ("RELEASE", "SET", "SHOW", "RESET", "DISCARD", "DEALLOCATE", "EXPLAIN", "VACUUM", "ANALYZE"):
            self.work(s, at, text, tagged, before_run)

    def work(self, s: Session, at: datetime, text: str, tagged: tuple[str, str, str], before_run: bool) -> None:
        sql = read_sql(text)
        if not sql.tables and not sql.opaque:
            return
        self.statements += 1
        entry, pack, request_id = tagged
        paused = s.seen is None or (at - s.seen).total_seconds() > PAUSE
        if (entry, request_id) != s.request or (paused and not request_id and s.open is None):
            self.runs += 1
            s.run = self.runs
        s.request, s.seen = (entry, request_id), at
        row = Statement(sql, entry, pack, s.run)
        if s.open is None:
            self.done.append(Transaction([row]))
            s.alone = before_run
        else:
            s.open.append(row)

    def end(self, s: Session, keep: bool) -> None:
        if s.open is None:
            self.headless += 1
        elif s.open and keep:
            self.done.append(Transaction(s.open))
        s.open, s.failed = None, False

    def error(self, pid: int) -> None:
        s = self.sessions.setdefault(pid, Session())
        if s.open is not None:
            s.failed = True
        elif s.alone:
            # Without a transaction the failed statement is the last one this process logged.
            self.remove_last(s)

    def remove_last(self, s: Session) -> None:
        for i in range(len(self.done) - 1, -1, -1):
            if self.done[i].statements[0].run == s.run:
                self.statements -= len(self.done[i].statements)
                del self.done[i]
                break
        s.alone = False


def parse_log(text: str) -> ParsedLog:
    reader, times, dropped = Reader(), [], 0
    for stamp, pid, level, body in events(text):
        try:
            at = datetime.fromisoformat(stamp)
        except ValueError:
            dropped += 1
            continue
        if level in ("ERROR", "FATAL", "PANIC"):
            reader.error(pid)
        elif level == "LOG" and (m := STATEMENT.match(body)):
            times.append(at)
            reader.message(pid, at, m[1], before_run=not body.startswith("duration"))
    unfinished = [s for s in reader.sessions.values() if s.open and not s.failed]
    for s in unfinished:
        reader.done.append(Transaction(s.open))
    if not reader.done and not times:
        raise InputError("log", EXPECTED)
    if not reader.done:
        raise InputError("log", "The log was read, but no table is read or written in it by a statement that succeeded. "
                         "Take a log while the system is in use.")
    warnings = []
    if unfinished:
        warnings.append(f"{len(unfinished)} transaction(s) were still open when the log ends. They are counted.")
    if reader.headless:
        warnings.append(f"{reader.headless} transaction(s) began before the log starts. "
                        "Their statements are read one by one, so a shared transaction may be missed.")
    if dropped:
        warnings.append(f"{dropped} line(s) carry a date that does not exist and were skipped.")
    return ParsedLog(reader.done, warnings, reader.statements, min(times), max(times))
