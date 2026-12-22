import os
import random
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import data, models

SCHEMA = Path(__file__).with_name("schema.sql").read_text()

FEATURES_SQL = """
WITH m AS (
  SELECT asset_id,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY vibration) FILTER (WHERE hour < %(base)s) AS v0,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY temperature) FILTER (WHERE hour < %(base)s) AS t0,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY current) FILTER (WHERE hour < %(base)s) AS c0,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY vibration) FILTER (WHERE hour >= %(last)s) AS v1,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY temperature) FILTER (WHERE hour >= %(last)s) AS t1,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY current) FILTER (WHERE hour >= %(last)s) AS c1
  FROM reading GROUP BY asset_id)
SELECT a.*, v1 / v0 - 1 AS dv, t1 - t0 AS dt, c1 / c0 - 1 AS dc, v1, t1, c1, v0, t0, c0
FROM asset a JOIN m ON m.asset_id = a.id ORDER BY a.id
"""


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset() -> None:
    rng = random.Random(7)
    with connect() as c:
        c.execute(SCHEMA)
        cur = c.cursor()
        for aid, name, kind, area, vib, temp, amps, mode, severity in data.ASSETS:
            c.execute("INSERT INTO asset VALUES (%s,%s,%s,%s)", (aid, name, kind, area))
            cur.executemany("INSERT INTO reading VALUES (%s,%s,%s,%s,%s)",
                            [(aid, h, *r) for h, r in enumerate(data.series(rng, (vib, temp, amps), mode, severity))])
        cur.executemany("INSERT INTO work_order VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", data.history())
        for kind, rows, mode in data.cases(seed=23, n=90):
            change, now = models.features(rows)
            add_case(c, kind, change, now, mode, "test set")
        c.execute("INSERT INTO release (version) VALUES ('v1')")


def add_case(c, kind, change, now, label, source) -> None:
    c.execute("INSERT INTO eval_case (kind, features, absolute, label, source) VALUES (%s,%s,%s,%s,%s)",
              (kind, list(change), list(now), label, source))


def machines(c) -> list[dict]:
    rows = c.execute(FEATURES_SQL, {"base": data.BASELINE_HOURS, "last": data.HOURS - 24}).fetchall()
    for r in rows:
        r["change"] = [r["dv"], r["dt"], r["dc"]]
        r["now"] = [r["v1"], r["t1"], r["c1"]]
    return rows


def production(c) -> str:
    return c.execute("SELECT version FROM release").fetchone()["version"]


def search(c, how: str, query: str, kind: str, limit: int = 4) -> list[dict]:
    orders = {r["id"]: r for r in c.execute("SELECT * FROM work_order WHERE kind = %s", (kind,))}
    column = "title || ' ' || notes"
    words = " | ".join(query.split())
    keyword = [r["id"] for r in c.execute(
        f"SELECT id FROM work_order WHERE kind = %(kind)s AND to_tsvector('english', {column}) @@ to_tsquery('english', %(q)s) "
        f"ORDER BY ts_rank(to_tsvector('english', {column}), to_tsquery('english', %(q)s)) DESC, id",
        {"kind": kind, "q": words})]
    if how == "hybrid":
        docs = {k: f"{r['title']} {r['notes']}" for k, r in orders.items()}
        keyword = models.fuse(keyword, models.vector_rank(query, docs))
    return [orders[k] for k in keyword[:limit]]
