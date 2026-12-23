import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from pydantic import ValidationError

from . import seed
from .messages import Message

SCHEMA = Path(__file__).with_name("schema.sql").read_text()
STORE_LIMIT = 5000
REJECTS_KEPT = 50


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def ingest(c: psycopg.Connection, store_id: str, raw: list, source: str) -> dict:
    """Validate each message on its own, so one bad reading never drops the batch; the key removes resends."""
    good, bad = [], []
    for item in raw:
        try:
            good.append(Message.model_validate(item))
        except ValidationError as ex:
            error = ex.errors()[0]
            where = ".".join(str(p) for p in error["loc"])
            reason = error["msg"].removeprefix("Value error, ")
            message_id = str(item.get("id", ""))[:60] if isinstance(item, dict) else ""
            bad.append((store_id, message_id, f"{where}: {reason}" if where else reason))
    c.execute("SELECT 1 FROM stores WHERE id = %s FOR UPDATE", (store_id,))
    before = c.execute("SELECT count(*) AS n FROM events WHERE store_id = %s", (store_id,)).fetchone()["n"]
    if before + len(good) > STORE_LIMIT * 2:
        raise OverflowError("This store's demo buffer is full. Press Reset sample shift.")
    with c.cursor() as cur:
        cur.executemany(
            "INSERT INTO events VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            [(store_id, m.id, m.minute, m.kind, m.code, m.item, m.cook_seconds) for m in good])
        accepted = cur.rowcount if good else 0
        cur.executemany("INSERT INTO rejects (store_id, message_id, reason) VALUES (%s, %s, %s)", bad)
    c.execute("DELETE FROM rejects WHERE id <= (SELECT max(id) FROM rejects) - %s", (REJECTS_KEPT,))
    result = {"accepted": accepted, "duplicates": len(good) - accepted, "rejected": len(bad)}
    c.execute("INSERT INTO batches (source, accepted, duplicates, rejected) VALUES (%s, %s, %s, %s)",
              (source, *result.values()))
    return result


def create() -> None:
    with connect() as c:
        c.execute(SCHEMA)
        for store_id, name in seed.STORES.items():
            c.execute("INSERT INTO stores VALUES (%s, %s)", (store_id, name))
            with c.cursor() as cur:
                cur.executemany("INSERT INTO forecast VALUES (%s, %s, %s)",
                                [(store_id, hour, n) for hour, n in enumerate(seed.DEMAND)])
    reset()


def reset() -> None:
    # No DROP here: its table locks deadlock against requests that are still reading.
    with connect() as c:
        c.execute("SELECT pg_advisory_xact_lock(1)")
        c.execute("SELECT 1 FROM stores ORDER BY id FOR UPDATE")
        for table in ("rejects", "batches", "events"):
            c.execute(f"DELETE FROM {table}")
        for store_id, name in seed.STORES.items():
            live = [m for m in seed.shift_messages(store_id)
                    if not (store_id == seed.OUTAGE_STORE and seed.held(m))]
            ingest(c, store_id, live, f"{name} gateway")
