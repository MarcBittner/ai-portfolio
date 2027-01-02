"""Runs one .sql file. It stands in for sqlplus (and for the sqlite3 tool, which the image does not have).

ORA_HASH is registered so the checksum query reads as it would on Oracle; the numbers differ from Oracle's.
Standard library only: the shell script starts this many times, with `python3 -S`.
"""

import json
import sqlite3
import sys
import zlib
from pathlib import Path

SQL = Path(__file__).resolve().parent / "sql"


def connect(path, old=None):
    db = sqlite3.connect(str(path), isolation_level=None, timeout=2)
    db.create_function("ORA_HASH", 1, lambda text: zlib.crc32(str(text).encode()), deterministic=True)
    if old:
        db.execute("ATTACH DATABASE ? AS OLDSYS", (str(old),))
    return db


def query(name):
    return (SQL / name).read_text()


def row_text(columns):
    return " || '|' || ".join(f"COALESCE(CAST({c} AS VARCHAR2(4000)), '~')" for c in columns)


def table_checksum(db, table, columns):
    sql = query("table_checksum.sql").replace("TABLE_NAME_HERE", table).replace("ROW_TEXT_HERE", row_text(columns))
    return tuple(db.execute(sql).fetchone())


def records(db):
    """Every table on the copy list: counted and summed on the restored side, and counted on the old one."""
    rows = []
    added_sql = query("rows_on_old.sql")
    for table, column_list, count, checksum in db.execute(query("copy_list.sql")).fetchall():
        row = {"table": table, "listed": count, "found": None, "same": False, "added": 0}
        try:
            found, summed = table_checksum(db, table, column_list.split(","))
            row["found"] = found
            row["same"] = found == count and summed == checksum
        except sqlite3.OperationalError as error:
            if "no such" not in str(error):
                raise
        now = db.execute(added_sql.replace("TABLE_NAME_HERE", table)).fetchone()[0]
        row["added"] = max(0, now - count)
        rows.append(row)
    return rows


def main(argv):
    """sqlrun.py NEW_DB [--old OLD_DB] (--records | FILE.sql [--tsv] [name=value ...])

    --records exits 3 when a table does not match the copy list."""
    new, rest = argv[0], argv[1:]
    old = None
    if rest[:1] == ["--old"]:
        old, rest = rest[1], rest[2:]
    if not Path(new).is_file():
        sys.exit(f"no database at {new}")
    db = connect(new, old)
    db.execute("BEGIN")
    name, options = rest[0], rest[1:]
    if name == "--records":
        rows = records(db)
        bad = [r for r in rows if not r["same"]]
        json.dump(
            {
                "tables": len(rows),
                "matching": len(rows) - len(bad),
                "rows": sum(r["listed"] for r in rows),
                "added": sum(r["added"] for r in rows),
                "list": rows,
            },
            sys.stdout,
            separators=(",", ":"),
        )
        print()
        db.execute("COMMIT")
        sys.exit(3 if bad else 0)
    else:
        params = dict(o.split("=", 1) for o in options if "=" in o)
        cursor = db.execute(query(name), params)
        if "--tsv" in options:
            for row in cursor:
                print("\t".join("" if v is None else str(v) for v in row))
        else:
            keys = [d[0].lower() for d in cursor.description or []]
            json.dump([dict(zip(keys, row, strict=True)) for row in cursor], sys.stdout, separators=(",", ":"))
            print()
    db.execute("COMMIT")


if __name__ == "__main__":
    main(sys.argv[1:])
