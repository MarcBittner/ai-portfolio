"""Runs a submission's own SQL in a throwaway in-memory SQLite database, with nothing but that database in reach."""
import re
import sqlite3
import time

from .spec import SpecError

STATEMENT_OPS = 300_000
REVIEW_OPS = 40_000_000
REVIEW_SECONDS = 6.0
PAGES = 64
MAX_ROWS = 1000

WALL_CLOCK = re.compile(r"'now'|\bcurrent_(date|time|timestamp)\b|\b(date|time|datetime|julianday|unixepoch)\s*\(\s*\)"
                        r"|\bstrftime\s*\(\s*'[^']*'\s*\)", re.IGNORECASE)
BLOCKED_FUNCTIONS = {"random", "randomblob", "load_extension", "zeroblob", "readfile", "writefile", "edit",
                     "fts3_tokenizer"}
READING = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
WRITING = {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE}
BUILDING = WRITING | {sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_CREATE_INDEX, sqlite3.SQLITE_REINDEX}

_limit = sqlite3.connect(":memory:")
_limit.execute("PRAGMA hard_heap_limit = 32000000")
_limit.close()


class Budget:
    def __init__(self):
        self.left, self.until, self.statement = REVIEW_OPS, time.monotonic() + REVIEW_SECONDS, 0

    def tick(self) -> int:
        self.left -= 1000
        self.statement += 1000
        return int(self.statement > STATEMENT_OPS or self.left < 0 or time.monotonic() > self.until)

    def spent(self) -> bool:
        return self.left < 0 or time.monotonic() > self.until


class Refused(Exception):
    """The submission's SQL failed: the environment or the check is at fault."""


class Box:
    """One case's database. `main` is the live state, `start` is an untouched copy of the seed."""

    def __init__(self, budget: Budget, seed: bytes | None = None, live: bytes | None = None):
        self.budget = budget
        self.reads: set[tuple[str, str]] = set()
        self.denied = ""
        self.c = sqlite3.connect(":memory:", isolation_level=None, cached_statements=0)
        self.c.execute("PRAGMA temp_store = MEMORY")
        self.c.execute("ATTACH ':memory:' AS start")
        if seed:
            self.c.deserialize(live or seed)
            self.c.deserialize(seed, name="start")
        self.c.execute(f"PRAGMA max_page_count = {PAGES}")
        self.c.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 200_000)
        self.c.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 1)
        self.c.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 200)
        self.c.setlimit(sqlite3.SQLITE_LIMIT_LIKE_PATTERN_LENGTH, 500)
        self.c.set_progress_handler(budget.tick, 1000)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.c.close()

    def image(self) -> bytes:
        return self.c.serialize()

    def _guard(self, allowed: set[int]):
        def decide(action, a, b, db, _trigger):
            if action == sqlite3.SQLITE_READ and db == "main":
                self.reads.add((a, b))
            if action == sqlite3.SQLITE_FUNCTION and (b or "").lower() in BLOCKED_FUNCTIONS:
                self.denied = f"function {b}() is not allowed, the result would differ between two replays"
                return sqlite3.SQLITE_DENY
            if action in allowed and not (action in WRITING and db == "start"):
                return sqlite3.SQLITE_OK
            self.denied = "a check may only read" if allowed is READING else "this statement is not allowed here"
            return sqlite3.SQLITE_DENY
        return decide

    def _run(self, sql: str, args: dict, allowed: set[int], script: bool = False):
        if WALL_CLOCK.search(sql):
            raise Refused("it reads the wall clock, so the same run would score differently tomorrow")
        self.denied, self.budget.statement = "", 0
        self.c.set_authorizer(self._guard(allowed))
        try:
            if script:
                return self.c.executescript(sql), []
            cur = self.c.execute(sql, args)
            return cur, cur.fetchmany(20)
        except sqlite3.IntegrityError:
            raise
        except MemoryError:
            raise Refused("it needs too much memory") from None
        except (sqlite3.Error, sqlite3.Warning, OverflowError) as e:
            if self.budget.spent():
                raise SpecError("This submission takes too long to replay. Use fewer runs or simpler SQL.") from None
            if "interrupted" in str(e):
                raise Refused("it runs too long") from None
            raise Refused(self.denied or str(e)) from None
        finally:
            self.c.set_authorizer(None)

    def build(self, seed: str) -> bytes:
        try:
            self._run(seed, {}, READING | BUILDING, script=True)
            self.c.execute("CREATE TABLE answer (text TEXT)")
        except (Refused, sqlite3.Error) as e:
            raise SpecError(f"seed: {e}") from None
        return self.image()

    def call(self, tool: dict, args: dict) -> tuple[str, str]:
        """Run one tool. Returns what the agent sees and one of: read, wrote, refused."""
        if set(args) != set(tool["params"]):
            wants = ", ".join(tool["params"]) or "no arguments"
            return f"refused: {tool['name']} takes {wants}", "refused"
        self.c.execute("BEGIN")
        shown, before = "", self.c.total_changes
        try:
            for sql in tool["sql"]:
                cur, rows = self._run(sql, args, READING | WRITING)
                shown = ("; ".join(", ".join("null" if v is None else str(v) for v in r) for r in rows) or "no rows"
                         ) if cur.description else f"{cur.rowcount} row{'' if cur.rowcount == 1 else 's'} changed"
            self.c.execute("COMMIT")
        except sqlite3.IntegrityError as e:
            self._rollback()
            return f"refused: {e}", "refused"
        except (Refused, SpecError):
            self._rollback()
            raise
        return shown[:400], "wrote" if self.c.total_changes > before else "read"

    def _rollback(self):
        if self.c.in_transaction:
            self.c.execute("ROLLBACK")

    def answer(self, text: str | None):
        if text is not None:
            self.c.execute("INSERT INTO answer VALUES (?)", (text,))

    def check(self, sql: str) -> tuple[bool, str, set[tuple[str, str]]]:
        """Returns passed, the reason it could not answer (or ''), and the columns it read."""
        self.reads = set()
        try:
            cur, rows = self._run(sql, {}, READING)
        except (Refused, sqlite3.IntegrityError) as e:
            return False, str(e), self.reads
        if cur.description is None or len(cur.description) != 1:
            return False, "it must return one value, 1 or 0", self.reads
        value = rows[0][0] if rows else None
        # NULL can be a legitimate "not there yet" for one run; the caller reports it only for the reference.
        if value is None:
            return False, "", self.reads | {("", "")}
        return value not in (0, 0.0, "", "0"), "", self.reads

    def snapshot(self) -> dict:
        out, total = {}, 0
        for (name,) in self.c.execute(
                "SELECT name FROM main.sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                ).fetchall():
            quoted = '"' + name.replace('"', '""') + '"'
            info = self.c.execute(f"PRAGMA main.table_info({quoted})").fetchall()
            pk = [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])]
            auto = not pk or (len(pk) == 1 and next(r[2] for r in info if r[1] == pk[0]).upper() == "INTEGER")
            cols = [r[1] for r in info]
            key = ", ".join('"' + k.replace('"', '""') + '"' for k in pk) or "rowid"
            self.budget.statement = 0
            rows = self.c.execute(f"SELECT {key}, * FROM main.{quoted}").fetchmany(MAX_ROWS + 1)
            total += len(rows)
            if total > MAX_ROWS:
                raise SpecError(f"The database holds more than {MAX_ROWS} rows. Use a smaller seed.")
            n = len(pk) or 1
            out[name] = {"cols": cols, "pk": pk, "auto": auto,
                         "rows": {r[:n]: dict(zip(cols, r[n:])) for r in rows}}
        return out
