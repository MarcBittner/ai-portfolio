"""Splits and runs a deployment script. SQLite stands in for SQL Server and only for statements both understand."""
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

NOW = "2026-06-20 21:30"
VERBS = re.compile(r"(?i)^(ALTER\s+TABLE|CREATE\s+(TABLE|(UNIQUE\s+)?((NON)?CLUSTERED\s+)?INDEX)|UPDATE|INSERT|DELETE|SELECT|"
                   r"DROP\s+(TABLE|INDEX))\b")
DENIED = {sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_PRAGMA}
MAX_SECONDS = 0.4
MAX_SECONDS_NIGHT = 3


class SqlError(Exception):
    pass


@dataclass
class Batch:
    line: int
    text: str
    sql: str


def no_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m[0].count("\n"), text, flags=re.DOTALL)
    return re.sub(r"--[^\n]*", "", text)


def setvars(text: str) -> dict[str, str]:
    return dict(re.findall(r'(?im)^\s*:setvar\s+(\w+)\s+"?([^"\n]*?)"?\s*$', no_comments(text)))


def batches(text: str) -> list[Batch]:
    """The batches between GO lines that do something, with the line each starts on."""
    values = {k.lower(): v for k, v in setvars(text).items()}
    out, start, lines = [], 1, []
    for n, line in enumerate([*no_comments(text).split("\n"), "GO"], 1):
        if not re.fullmatch(r"(?i)\s*GO\s*;?\s*", line):
            lines.append(line)
            continue
        kept = [x for x in lines if not re.match(r"(?i)\s*(:setvar|:on error|PRINT\b|USE\s+\[?[\w$().-]+\]?\s*;?\s*$|SET\s+"
                                                 r"(ANSI_|QUOTED_|ARITH|CONCAT|NUMERIC|NOCOUNT))", x)]
        first = next((i for i, x in enumerate(kept) if x.strip()), None)
        if first is not None:
            body = "\n".join(kept).strip()
            body = re.sub(r"\$\((\w+)\)", lambda m: values.get(m[1].lower(), m[0]), body)
            out.append(Batch(start + lines.index(kept[first]), body, translate(body)))
        start, lines = n + 1, []
    return out


def translate(sql: str) -> str:
    sql = re.sub(r"\bN'", "'", sql)
    sql = re.sub(r"(?i)\bGETDATE\(\)|\bSYSDATETIME\(\)", f"'{NOW}'", sql)
    return re.sub(r"(?i)\bCREATE\s+(UNIQUE\s+)?(?:NONCLUSTERED\s+|CLUSTERED\s+)?INDEX\s+(\[?\w+\]?)\s+ON\s+"
                  r"(?:\[?dbo\]?\.)?(\[?\w+\]?)", r"CREATE \1INDEX [dbo].\2 ON \3", sql)


def statements(sql: str) -> list[str]:
    """Split at each semicolon that is not inside quotes or brackets."""
    out, part = [], []
    for piece in re.findall(r"""'[^']*(?:'|\Z)|"[^"]*(?:"|\Z)|\[[^\]]*(?:\]|\Z)|;|[^'"\[;]+""", sql):
        part.append(piece)
        if piece == ";":
            out.append("".join(part).strip())
            part = []
    return [s for s in [*out, "".join(part).strip()] if s.strip(" ;\n")]


def cannot_run(text: str) -> str:
    """The first statement that this page cannot run, with its line, or nothing."""
    for b in batches(text):
        for one in statements(b.sql):
            if not VERBS.match(one):
                return f"The batch at line {b.line} has '{' '.join(one.split()[:2])[:60]}'."
    return ""


class Database:
    """One connection to the customer's file, attached as dbo so that [dbo].[Loan] works as written."""

    def __init__(self, path: Path):
        self.path, self.spent = path, 0.0
        self.db = sqlite3.connect(":memory:", isolation_level=None, timeout=0)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
        self.db.execute("PRAGMA temp_store=MEMORY")
        self.db.execute("PRAGMA max_page_count=500")
        self.attach()

    def attach(self):
        self.db.set_authorizer(None)
        self.db.execute("ATTACH DATABASE ? AS dbo", (str(self.path),))
        self.db.execute("PRAGMA dbo.synchronous=OFF")
        self.db.execute("PRAGMA dbo.max_page_count=1500")
        self.db.set_authorizer(lambda action, *a: sqlite3.SQLITE_DENY if action in DENIED or "load_extension" in a
                               else sqlite3.SQLITE_OK)

    def detach(self):
        self.db.set_authorizer(None)
        self.db.execute("DETACH DATABASE dbo")

    def close(self):
        self.db.close()

    def run(self, batch: Batch):
        """Each statement stands on its own, as in SQL Server without an open transaction."""
        for one in statements(batch.sql):
            if not VERBS.match(one):
                raise SqlError(f"Msg 102, Level 15, State 1, Line {batch.line}\nThis copy does not run "
                               f"'{' '.join(one.split()[:2])[:60]}'. It runs tables, columns, indexes and data changes only.")
            began = time.monotonic()
            end = began + min(MAX_SECONDS, MAX_SECONDS_NIGHT - self.spent)
            self.db.set_progress_handler(lambda end=end: time.monotonic() > end, 5_000)
            try:
                self.db.execute(one).fetchmany(1)
            except (sqlite3.Error, sqlite3.Warning, MemoryError) as e:
                raise SqlError(self.message(str(e), one, batch.line)) from None
            finally:
                self.db.set_progress_handler(None, 0)
                self.spent += time.monotonic() - began

    def message(self, error: str, sql: str, line: int) -> str:
        """The SQL Server wording and number for the same mistake, with the values from this database."""
        def msg(number, level, text, state=1):
            return f"Msg {number}, Level {level}, State {state}, Line {line}\n{text}"
        name = error.rsplit(":", 1)[-1].strip()
        m = re.match(r"(?i)CREATE UNIQUE INDEX \[dbo\]\.\[?(\w+)\]? ON \[?(\w+)\]?\s*\(\[?(\w+)\]?", sql)
        if m and "UNIQUE constraint" in error:
            index, table, column = m.groups()
            row = self.db.execute(f"SELECT [{column}] FROM dbo.[{table}] GROUP BY 1 HAVING COUNT(*) > 1").fetchone()
            return msg(1505, 16, f"The CREATE UNIQUE INDEX statement terminated because a duplicate key was found for "
                       f"the object name 'dbo.{table}' and the index name '{index}'. "
                       f"The duplicate key value is ({row[0] if row else '?'}).")
        for sign, number, level, text in (
            ("locked", 1222, 16, "Lock request time out period exceeded."),
            ("duplicate column name", 2705, 16, ("Column names in each table must be unique. Column name "
             f"'{name}' is specified more than once.")),
            ("no such column", 207, 16, f"Invalid column name '{name.strip(chr(34))}'."),
            ("no column named", 207, 16, f"Invalid column name '{error.rsplit(' ', 1)[-1]}'."),
            ("no such table", 208, 16, f"Invalid object name '{name}'."),
            ("already exists", 2714, 16, "There is already an object with this name in the database: " + error),
            ("UNIQUE constraint", 2627, 14, f"Violation of a unique key on {name}. Cannot insert duplicate key."),
            ("NOT NULL constraint", 515, 16, f"Cannot insert the value NULL into {name}. The column does not allow nulls."),
            ("not authorized", 229, 14, "Permission was denied for this statement."),
            ("prohibited", 229, 14, "Permission was denied for this statement."),
            ("interrupted", -2, 11, "Timeout expired. The statement took too long and was stopped."),
            ("full", 1105, 17, "Could not allocate space. The file is full."),
        ):
            if sign in error:
                return msg(number, level, text)
        return msg(102, 15, f"Incorrect syntax or value: {error}.")


def shape(path: Path) -> dict:
    db = sqlite3.connect(path)
    try:
        tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite%'")]
        q = {t: t.replace("]", "") for t in tables}
        out = {
            "columns": {t: [r[1] for r in db.execute(f"PRAGMA table_info([{q[t]}])")] for t in tables},
            "indexes": [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='index' AND sql NOT NULL")],
            "rows": {t: db.execute(f"SELECT COUNT(*) FROM [{q[t]}]").fetchone()[0] for t in tables},
            "version": "", "runonce": []}
        if "Version" in out["columns"].get("ReleaseHistory", []):
            row = db.execute("SELECT Version FROM ReleaseHistory ORDER BY rowid DESC LIMIT 1").fetchone()
            out["version"] = str(row[0]) if row else ""
        if "ScriptId" in out["columns"].get("RunOnceHistory", []):
            out["runonce"] = [r[0] for r in db.execute("SELECT ScriptId FROM RunOnceHistory ORDER BY 1")]
        return out
    finally:
        db.close()


def content(path: Path) -> int:
    db = sqlite3.connect(path)
    try:
        return hash(tuple(db.iterdump()))
    finally:
        db.close()
