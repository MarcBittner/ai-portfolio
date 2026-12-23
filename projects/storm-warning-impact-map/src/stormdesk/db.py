import os
import threading
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import scenario as sc

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()
# One demo database is shared by all visitors; writes are serialised.
LOCK = threading.RLock()


@contextmanager
def connect():
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn:
        yield conn


def ingest(conn, step: int) -> None:
    known = {g[0] for g in sc.GAUGES}
    messages = [(g, sc.STAGES[g][step], step) for g in sorted(known)]
    messages = sc.BAD_MESSAGES.get(step, []) + messages
    for gauge, stage, claimed in messages:
        row = conn.execute("SELECT stage_ft FROM readings WHERE gauge_id = %s ORDER BY step DESC LIMIT 1",
                           (gauge,)).fetchone()
        reason = sc.check_reading(gauge, stage, claimed, step, known, row["stage_ft"] if row else None)
        if reason:
            conn.execute("INSERT INTO rejected (step, source, reason) VALUES (%s, %s, %s)", (step, gauge, reason))
        else:
            conn.execute("INSERT INTO readings VALUES (%s, %s, %s, %s)", (gauge, step, stage, sc.RAIN[gauge][step]))
    lon, lat, gust = sc.CELLS[step]
    conn.execute("INSERT INTO cell VALUES (%s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
                 (step, gust, sc.CELL_HEADING, sc.CELL_SPEED_MPH, lon, lat))


def reset() -> None:
    with LOCK, connect() as conn:
        conn.execute(SCHEMA)
        for name, pop, w, s, e, n in sc.COUNTIES:
            conn.execute("INSERT INTO counties VALUES (%s, %s, ST_MakeEnvelope(%s, %s, %s, %s, 4326))",
                         (name, pop, w, s, e, n))
        line = ", ".join(f"{x} {y}" for x, y in sc.RIVER[1])
        conn.execute("INSERT INTO rivers VALUES (%s, ST_GeomFromText(%s, 4326))",
                     (sc.RIVER[0], f"LINESTRING({line})"))
        for gid, name, order, action, flood, lon, lat in sc.GAUGES:
            conn.execute("INSERT INTO gauges VALUES (%s, %s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
                         (gid, name, order, action, flood, lon, lat))
        for name, kind, lon, lat in sc.SITES:
            conn.execute("INSERT INTO sites (name, kind, geom) VALUES (%s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
                         (name, kind, lon, lat))
        for step in range(sc.HISTORY_STEPS + 1):
            ingest(conn, step)
        conn.execute("INSERT INTO clock VALUES (%s)", (sc.HISTORY_STEPS,))


def init() -> None:
    reset()
