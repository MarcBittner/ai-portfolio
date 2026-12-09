"""One isolated SQLite database per app. Every limit is enforced by the engine, not by reading the SQL text."""

from __future__ import annotations

import contextlib
import sqlite3
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from .plans import PLANS, Plan
from .ratelimit import TokenBucket

PAGE = 4096
MAX_VALUE_BYTES = 100_000
MAX_SQL_CHARS = 4000

_ALLOWED = {getattr(sqlite3, f"SQLITE_{n}") for n in (
    "SELECT", "READ", "INSERT", "UPDATE", "DELETE", "FUNCTION", "RECURSIVE", "REINDEX", "ALTER_TABLE",
    "CREATE_TABLE", "CREATE_INDEX", "CREATE_VIEW", "DROP_TABLE", "DROP_INDEX", "DROP_VIEW")}


def _authorize(action, arg1, arg2, db, source):
    if action not in _ALLOWED:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() == "load_extension":
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


@dataclass
class Result:
    ok: bool
    code: str
    message: str
    columns: list[str] = field(default_factory=list)
    rows: list[list] = field(default_factory=list)
    changed: int = 0
    ms: float = 0.0
    truncated: bool = False
    retry_after: float = 0.0


def _cell(v):
    if isinstance(v, bytes):
        return f"<{len(v)} bytes>"
    if isinstance(v, str) and len(v) > 200:
        return v[:200] + "..."
    if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
        return str(v)
    return v


class AppDatabase:
    def __init__(self, app_id: str, name: str, plan: str = "free", clock: Callable[[], float] = time.monotonic):
        self.id, self.name = app_id, name
        self.clock = clock
        self.lock = threading.Lock()
        self.served = self.refused = 0
        self.db = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
        self.db.execute(f"PRAGMA page_size={PAGE}")
        self.db.execute("PRAGMA hard_heap_limit=67108864")
        self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_VALUE_BYTES)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        self._apply_plan(PLANS[plan])
        self.db.set_authorizer(_authorize)

    def _apply_plan(self, plan: Plan) -> None:
        self.plan = plan
        self.db.execute(f"PRAGMA max_page_count={plan.storage_kb * 1024 // PAGE}")
        self.bucket = TokenBucket(plan.per_second, plan.burst, self.clock)

    @contextlib.contextmanager
    def _admin(self):
        self.db.set_authorizer(None)
        try:
            yield self.db
        finally:
            self.db.set_authorizer(_authorize)

    def _pragma(self, name: str) -> int:
        return self.db.execute(f"PRAGMA {name}").fetchone()[0]

    def set_plan(self, name: str) -> str | None:
        """Change plan. Returns a reason when the data does not fit the new quota."""
        plan = PLANS[name]
        with self.lock, self._admin() as db:
            pages = plan.storage_kb * 1024 // PAGE
            if self._pragma("page_count") > pages:
                # VACUUM attaches a scratch database internally.
                db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 1)
                try:
                    db.execute("VACUUM")
                finally:
                    db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
            if self._pragma("page_count") > pages:
                return f"data is larger than the {plan.storage_kb} KB allowed on {name}; delete some first"
            self._apply_plan(plan)
        return None

    def usage(self) -> dict:
        with self.lock, self._admin() as db:
            used = (self._pragma("page_count") - self._pragma("freelist_count")) * PAGE // 1024
            tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY rowid")]
        return {"id": self.id, "name": self.name, "plan": self.plan.public(), "used_kb": used, "tables": tables,
                "tokens": self.bucket.available(), "served": self.served, "refused": self.refused}

    def query(self, sql: str) -> Result:
        wait = self.bucket.take()
        if wait:
            self.refused += 1
            return Result(False, "rate_limited", f"429: over {self.plan.per_second:g} requests a second", retry_after=round(wait, 2))
        result = self.execute(sql)
        if result.ok:
            self.served += 1
        else:
            self.refused += 1
        return result

    def execute(self, sql: str) -> Result:
        if len(sql) > MAX_SQL_CHARS:
            return Result(False, "too_large", f"statement is longer than {MAX_SQL_CHARS} characters")
        with self.lock:
            start = time.perf_counter()
            deadline = start + self.plan.query_ms / 1000
            self.db.set_progress_handler(lambda: time.perf_counter() > deadline, 500)
            try:
                cur = self.db.execute(sql)
                rows = cur.fetchmany(self.plan.max_rows + 1) if cur.description else []
                cols = [d[0] for d in cur.description or []]
                changed = max(cur.rowcount, 0)
                cur.close()
            except (sqlite3.Error, sqlite3.Warning, MemoryError, UnicodeError, ValueError) as exc:
                return self._failure(exc, (time.perf_counter() - start) * 1000)
            finally:
                self.db.set_progress_handler(None, 0)
            ms = (time.perf_counter() - start) * 1000
        cut = len(rows) > self.plan.max_rows
        rows = [[_cell(v) for v in r] for r in rows[: self.plan.max_rows]]
        message = f"{len(rows)} rows" if cols else f"{changed} rows changed"
        if cut:
            message += f" (cut at the {self.plan.name} plan's row limit)"
        return Result(True, "ok", message, cols, rows, changed, round(ms, 1), cut)

    def _failure(self, exc: BaseException, ms: float) -> Result:
        text = str(exc)
        low = text.lower()
        if "interrupted" in low:
            code, msg = "time_limit", f"query stopped at the {self.plan.query_ms} ms limit of the {self.plan.name} plan"
        elif "database or disk is full" in low:
            code, msg = "storage_quota", f"storage quota reached ({self.plan.storage_kb} KB); the write was rolled back, reads still work"
        elif "not authorized" in low or "too many attached" in low or "prohibited" in low:
            code, msg = "forbidden", "not allowed: an app can only touch its own tables"
        elif "too big" in low or isinstance(exc, MemoryError) or "out of memory" in low:
            code, msg = "too_large", f"a single value is limited to {MAX_VALUE_BYTES} bytes"
        else:
            code, msg = "sql_error", text[:300]
        return Result(False, code, msg, ms=round(ms, 1))

    def seed(self, rows: int = 5) -> None:
        with self.lock, self._admin() as db:
            tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            for table in tables:
                quoted = '"' + table.replace('"', '""') + '"'
                cols = [c for c in db.execute(f"PRAGMA table_info({quoted})") if not (c[5] and "INT" in c[2].upper())]
                if not cols:
                    continue
                names = ",".join('"' + c[1].replace('"', '""') + '"' for c in cols)
                marks = ",".join("?" * len(cols))
                for i in range(1, rows + 1):
                    values = [_sample(c[1], c[2], i) for c in cols]
                    # A CHECK constraint the model invented may reject synthetic values.
                    with contextlib.suppress(sqlite3.Error):
                        db.execute(f"INSERT INTO {quoted} ({names}) VALUES ({marks})", values)


def _sample(column: str, kind: str, i: int):
    name, kind = column.lower(), kind.upper()
    if name.endswith("id"):
        return i
    if "INT" in kind or "BOOL" in kind:
        return i * 10
    if any(k in kind for k in ("REAL", "FLOA", "DOUB", "NUM", "DEC")):
        return i * 1.5
    if "DATE" in kind or "TIME" in kind or name.endswith("_at"):
        return f"2026-01-0{i} 12:00:00"
    return f"{name}_{i}"
