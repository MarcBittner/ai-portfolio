"""Restore a SQL dump into an empty SQLite database and check what came back."""

import hashlib
import sqlite3
import time
from datetime import datetime

STEPS = [
    ("opens", "The backup opens"),
    ("tables", "Every table is there"),
    ("counts", "Row counts match"),
    ("checksum", "Contents match (checksum)"),
    ("fresh", "The newest record is recent enough"),
]


def dump(con: sqlite3.Connection) -> str:
    return "\n".join(con.iterdump()) + "\n"


def _tables(con: sqlite3.Connection) -> list[str]:
    query = "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
    return [name for (name,) in con.execute(query)]


def numbers(con: sqlite3.Connection) -> dict:
    """Row count and checksum per table: what a backup job writes down next to the dump."""
    result = {}
    for table in _tables(con):
        digest = hashlib.sha256()
        count = 0
        for row in con.execute(f'SELECT * FROM "{table}" ORDER BY id'):
            digest.update(repr(row).encode())
            count += 1
        result[table] = {"rows": count, "sha256": digest.hexdigest()}
    return result


def _newest(con: sqlite3.Connection) -> str | None:
    found = [con.execute(f'SELECT MAX(recorded_at) FROM "{t}"').fetchone()[0] for t in _tables(con)]
    return max((f for f in found if f), default=None)


def _restore(text: str) -> tuple[sqlite3.Connection, str | None]:
    """Returns the database and, when the dump could not be loaded whole, why."""
    con = sqlite3.connect(":memory:")
    try:
        con.executescript(text)
    except sqlite3.Error as error:
        kind = str(error).split(":")[0]
        return con, f"Loading stopped part way (database message: {kind}). The file is cut off or damaged."
    # A dump ends with COMMIT. Cut between two statements it loads without an error.
    if con.in_transaction:
        return con, "The file ends before the final COMMIT, so the load never finished."
    verdict = con.execute("PRAGMA integrity_check").fetchone()[0]
    if verdict != "ok":
        return con, "The restored database fails its own integrity check."
    return con, None


def _count(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def check_backup(text: str, written: dict, *, promise_hours: int, now: str) -> dict:
    started = time.perf_counter()
    con, broken = _restore(text)
    outcome: dict[str, tuple[str, str]] = {}
    rows, newest, age = 0, None, None
    try:
        if broken:
            outcome["opens"] = ("failed", broken)
        else:
            outcome["opens"] = ("passed", "Loaded to the end into an empty database.")
            found = numbers(con)
            missing = sorted(set(written) - set(found))
            outcome["tables"] = (
                ("failed", f"Missing: {', '.join(missing)}.")
                if missing
                else ("passed", f"{len(written)} of {len(written)} tables are there.")
            )
            rows = sum(t["rows"] for t in found.values())
            expected = sum(t["rows"] for t in written.values())
            wrong = [
                f"{name}: {found.get(name, {}).get('rows', 0):,} of {w['rows']:,}"
                for name, w in written.items()
                if found.get(name, {}).get("rows") != w["rows"]
            ]
            if wrong:
                gap = expected - rows
                short = f"{_count(abs(gap), 'row')} {'short' if gap >= 0 else 'too many'}. "
                outcome["counts"] = ("failed", short + "; ".join(wrong) + ".")
            else:
                outcome["counts"] = ("passed", f"{rows:,} rows, as written at backup time.")
            differ = [n for n, w in written.items() if found.get(n, {}).get("sha256") != w["sha256"]]
            outcome["checksum"] = (
                ("failed", f"Different from what was written down: {', '.join(differ)}.")
                if differ
                else ("passed", "Every table has the same fingerprint as at backup time.")
            )
            newest = _newest(con)
            if newest is None:
                outcome["fresh"] = ("failed", "There is no record to date.")
            else:
                age = (datetime.fromisoformat(now) - datetime.fromisoformat(newest)).total_seconds() / 3600
                age = round(age)
                outcome["fresh"] = (
                    "passed" if age <= promise_hours else "failed",
                    f"It is {_count(age, 'hour')} old. The promise is at most {promise_hours}.",
                )
    finally:
        con.close()
    steps = [
        {"key": key, "name": name, "status": status, "detail": detail}
        for key, name in STEPS
        for status, detail in [outcome.get(key, ("not run", "The backup did not open."))]
    ]
    return {
        "steps": steps,
        "proven": all(s["status"] == "passed" for s in steps),
        "readable": all(s["status"] == "passed" for s in steps if s["key"] != "fresh"),
        "newest": newest,
        "age_hours": age,
        "rows": rows,
        "seconds": time.perf_counter() - started,
    }
