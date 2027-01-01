"""Ask SQLite which columns a statement reads, conditions and joins included."""

import re
import sqlite3


def reads(schema, sql):
    """(table, column) pairs read by `sql`. Column "" means the table's rows alone were counted."""
    if re.search(r"\b(USING|NATURAL)\b", re.sub(r"'[^']*'", "''", sql), re.IGNORECASE):
        # SQLite reports no join column for these forms, so a dependency would be lost.
        raise ValueError("Write every join with ON")
    db = sqlite3.connect(":memory:", cached_statements=0)
    for table, columns in schema.items():
        db.execute(f"CREATE TABLE {table} ({', '.join(columns)})")
    seen = set()

    def note(action, table, column, *_):
        if action == sqlite3.SQLITE_READ and table in schema:
            seen.add((table, column or ""))
        return sqlite3.SQLITE_OK

    db.set_authorizer(note)
    db.execute("EXPLAIN " + sql).fetchall()
    db.close()
    return seen
