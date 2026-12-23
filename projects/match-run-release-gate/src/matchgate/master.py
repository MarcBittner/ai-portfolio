"""Survivorship: one winning source value per field. The same ranking SQL runs on two engines."""

from __future__ import annotations

import sqlite3

import duckdb
import pyarrow as pa

from .synth import FIELDS, TRUST, Record

# DuckDB sorts NULLs last on ascending order, SQLite sorts them first.
RANKINGS = {
    "trusted_then_fresh": "trust DESC, age_days ASC NULLS LAST, record_id",
    "freshest_wins": "age_days ASC, trust DESC, record_id",
}
CLAIMS_SCHEMA = pa.schema(
    [("canonical_id", pa.string()), ("field", pa.string()), ("value", pa.string()), ("source", pa.string()),
     ("record_id", pa.string()), ("trust", pa.float64()), ("age_days", pa.int64())]
)


def claims(records: list[Record], canonical: dict[str, str]) -> list[dict]:
    return [
        {"canonical_id": canonical[r.id], "field": f, "value": r.values[f], "source": r.source,
         "record_id": r.id, "trust": TRUST[r.source], "age_days": r.age_days}
        for r in records
        for f in FIELDS[r.kind]
    ]


def survivor_sql(ranking: str, blank_is_missing: bool) -> str:
    keep = "value IS NOT NULL" + (" AND value <> ''" if blank_is_missing else "")
    return f"""SELECT canonical_id, field, value, source, record_id, trust, age_days
FROM (
  SELECT *, row_number() OVER (PARTITION BY canonical_id, field ORDER BY {RANKINGS[ranking]}) AS rn
  FROM claims
  WHERE {keep}
) ranked
WHERE rn = 1
ORDER BY canonical_id, field"""


def on_duckdb(rows: list[dict], sql: str) -> list[dict]:
    con = duckdb.connect(config={"threads": 1, "memory_limit": "128MB"})
    try:
        con.register("claims", pa.Table.from_pylist(rows, schema=CLAIMS_SCHEMA))
        cursor = con.execute(sql)
        names = [c[0] for c in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
    finally:
        con.close()


def on_sqlite(rows: list[dict], sql: str) -> list[dict]:
    con = sqlite3.connect(":memory:")
    try:
        columns = CLAIMS_SCHEMA.names
        con.execute(f"CREATE TABLE claims ({', '.join(columns)})")
        con.executemany(f"INSERT INTO claims VALUES ({', '.join('?' * len(columns))})",
                        [[r[c] for c in columns] for r in rows])
        cursor = con.execute(sql)
        names = [c[0] for c in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
    finally:
        con.close()


def disagreements(left: list[dict], right: list[dict]) -> list[dict]:
    other = {(r["canonical_id"], r["field"]): r for r in right}
    out = []
    for row in left:
        match = other.get((row["canonical_id"], row["field"]))
        if match and match["value"] != row["value"]:
            out.append({"canonical_id": row["canonical_id"], "field": row["field"],
                        "duckdb": f"{row['value']} ({row['source']})",
                        "sqlite": f"{match['value']} ({match['source']})"})
    return out
