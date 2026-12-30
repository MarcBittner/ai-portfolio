"""Runs a proposed view on a private in-memory copy of the data and judges it against the source."""

import math
import re
import sqlite3
import threading

from viewgate import data

MAX_STEPS = 4_000_000
MAX_ROWS = 2_000
MAX_COLUMNS = 12
ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
BANNED_FUNCTIONS = {"load_extension", "zeroblob", "randomblob", "printf", "format"}
LIMITS = [("SQLITE_LIMIT_LENGTH", 2_000), ("SQLITE_LIMIT_SQL_LENGTH", 4_000), ("SQLITE_LIMIT_COLUMN", 40),
          ("SQLITE_LIMIT_COMPOUND_SELECT", 8), ("SQLITE_LIMIT_EXPR_DEPTH", 40), ("SQLITE_LIMIT_ATTACHED", 0),
          ("SQLITE_LIMIT_LIKE_PATTERN_LENGTH", 80)]
CONTRACT = ["day", "client", "channel", "spend_cents", "conversions"]
_SLOTS = threading.Semaphore(2)


class Refused(ValueError):
    pass


def build(feed_late=False):
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA hard_heap_limit=100000000")
    db.executescript(data.SCHEMA)
    for table, rows in zip(("raw_spend", "raw_conversions", "campaigns", "campaign_labels"),
                           data.rows(feed_late), strict=True):
        db.executemany(f"INSERT INTO {table} VALUES({','.join('?' * len(rows[0]))})", rows)
    db.commit()
    return db


def _strip_comments(sql):
    return re.sub(r"(?s)--[^\n]*|/\*.*?\*/", " ", sql)


def _clean(value):
    if isinstance(value, bytes):
        return "(binary)"
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def execute(sql, feed_late=False):
    """One read-only SELECT on a fresh copy of the data: (columns, rows as dicts)."""
    sql = sql.strip().rstrip(";")
    if not re.match(r"(?i)(select|with)\b", _strip_comments(sql).lstrip()):
        raise Refused("A view is one SELECT statement.")
    with _SLOTS:
        db = build(feed_late)
        try:
            for name, value in LIMITS:
                db.setlimit(getattr(sqlite3, name), value)
            steps = [0]

            def authorize(action, first, second, _db, _source):
                if action not in ALLOWED or (action == sqlite3.SQLITE_FUNCTION and second.lower() in BANNED_FUNCTIONS):
                    return sqlite3.SQLITE_DENY
                if action == sqlite3.SQLITE_READ and first.lower().startswith(("sqlite_", "pragma_")):
                    return sqlite3.SQLITE_DENY
                return sqlite3.SQLITE_OK

            def progress():
                steps[0] += 1_000
                return steps[0] > MAX_STEPS

            db.set_authorizer(authorize)
            db.set_progress_handler(progress, 1_000)
            cursor = db.execute(sql)
            columns = [c[0] for c in cursor.description]
            if len(columns) > MAX_COLUMNS:
                raise Refused(f"A view here has at most {MAX_COLUMNS} columns.")
            if len(set(columns)) != len(columns):
                raise Refused("Two columns have the same name.")
            rows = cursor.fetchmany(MAX_ROWS + 1)
            if len(rows) > MAX_ROWS:
                raise Refused(f"The view returns more than {MAX_ROWS:,} rows.")
            return columns, [dict(zip(columns, map(_clean, r), strict=True)) for r in rows]
        except sqlite3.Error as error:
            if "interrupted" in str(error):
                raise Refused("Stopped: the statement does too much work.") from None
            raise Refused(f"SQL error: {str(error)[:200]}") from None
        except (MemoryError, sqlite3.Warning, UnicodeError) as error:
            raise Refused(f"SQL refused: {type(error).__name__}") from None
        finally:
            db.close()


def source(feed_late=False):
    """What the source tables say, computed without the view."""
    spend, conversions, _, _ = data.rows(feed_late)
    totals = {c: {"spend_cents": 0, "conversions": 0} for c in data.CLIENTS}
    keys = set()
    for day, client, channel, _, cents in spend:
        totals[client]["spend_cents"] += cents
        keys.add((day, client, channel))
    for _, client, _, n in conversions:
        totals[client]["conversions"] += n
    return totals, keys


def _number(value):
    return value if isinstance(value, int | float) else 0


def dashboard(rows):
    clients = {c: {"client": c, "spend_cents": 0, "conversions": 0, "days": dict.fromkeys(data.DAYS, 0)} for c in data.CLIENTS}
    for row in rows:
        entry = clients.get(row.get("client"))
        if not entry:
            continue
        entry["spend_cents"] += _number(row.get("spend_cents"))
        entry["conversions"] += _number(row.get("conversions"))
        if row.get("day") in entry["days"]:
            entry["days"][row["day"]] += _number(row.get("spend_cents"))
    return [{**c, "days": list(c["days"].values())} for c in clients.values()]


def _money(cents):
    return f"${cents / 100:,.2f}"


def check(sql, feed_late=False):
    columns, rows = execute(sql, feed_late)
    totals, keys = source(feed_late)
    checks = []

    def add(ident, title, passed, detail):
        checks.append({"id": ident, "title": title, "passed": passed, "detail": detail})

    missing = [c for c in CONTRACT if c not in columns]
    add("columns", "The dashboard still finds its columns", not missing,
        f"Missing: {', '.join(missing)}. The front end reads these by name." if missing else ", ".join(CONTRACT))

    key_columns = ["day", "client", "channel"]
    if set(key_columns) <= set(columns):
        seen = [tuple(r[k] for k in key_columns) for r in rows]
        repeated = len(seen) - len(set(seen))
        add("grain", "One row per day, client and channel", not repeated,
            f"{repeated} rows repeat a key." if repeated else f"{len(rows)} rows, no key twice.")
        lost = sorted(keys - set(seen))
        add("coverage", "No day or client drops out", not lost,
            f"{len(lost)} of {len(keys)} day rows are gone, first: {lost[0][0]} {lost[0][1]} {lost[0][2]}." if lost else f"All {len(keys)} day rows are there.")
    else:
        add("grain", "One row per day, client and channel", False, "Cannot be checked: a key column is missing.")
        add("coverage", "No day or client drops out", False, "Cannot be checked: a key column is missing.")

    shown = dashboard(rows)
    for ident, title, column, fmt in (("spend", "Spend matches the source rows", "spend_cents", _money),
                                      ("conversions", "Conversions match the source rows", "conversions", str)):
        if column not in columns or "client" not in columns:
            add(ident, title, False, "Cannot be checked: the column is missing.")
            continue
        wrong = [f"{c['client']}: view {fmt(c[column])}, source {fmt(totals[c['client']][column])}"
                 for c in shown if c[column] != totals[c["client"]][column]]
        add(ident, title, not wrong, "; ".join(wrong) if wrong else "Every client total equals the source.")

    late = [ch for ch in data.CHANNELS if not any(k[0] == data.LAST_DAY.isoformat() and k[2] == ch for k in keys)]
    add("fresh", "Every feed has yesterday's rows", not late,
        f"No {', '.join(late)} spend for {data.LAST_DAY}. This is the data, not the SQL: rerun the extract." if late else f"Both feeds reach {data.LAST_DAY}.")

    return {"passed": all(c["passed"] for c in checks), "checks": checks, "columns": columns,
            "rows": rows[:8], "row_count": len(rows), "clients": shown}
