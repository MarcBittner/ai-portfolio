from __future__ import annotations

import threading

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from channelhub import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
  sid text PRIMARY KEY,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS products (
  sid text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  sku text NOT NULL,
  title text NOT NULL,
  category text NOT NULL,
  brand text NOT NULL DEFAULT '',
  upc text NOT NULL DEFAULT '',
  color text NOT NULL DEFAULT '',
  material text NOT NULL DEFAULT '',
  condition text NOT NULL DEFAULT 'new',
  weight_g integer NOT NULL DEFAULT 0,
  price_cents integer NOT NULL,
  qty integer NOT NULL CHECK (qty >= 0),
  version integer NOT NULL DEFAULT 1,
  PRIMARY KEY (sid, sku)
);
CREATE TABLE IF NOT EXISTS listings (
  sid text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  sku text NOT NULL,
  channel text NOT NULL,
  status text NOT NULL,
  external_id text,
  error jsonb,
  channel_qty integer,
  channel_price_cents integer,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (sid, sku, channel)
);
CREATE TABLE IF NOT EXISTS jobs (
  id bigserial PRIMARY KEY,
  sid text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  sku text NOT NULL,
  channel text NOT NULL,
  status text NOT NULL,
  attempts integer NOT NULL DEFAULT 0,
  rate_waits integer NOT NULL DEFAULT 0,
  seeded boolean NOT NULL DEFAULT false,
  not_before timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  latency_ms integer,
  error jsonb
);
CREATE INDEX IF NOT EXISTS jobs_claim ON jobs (status, not_before);
CREATE INDEX IF NOT EXISTS jobs_sid ON jobs (sid, id);
CREATE TABLE IF NOT EXISTS orders (
  id bigserial PRIMARY KEY,
  sid text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  channel text NOT NULL,
  order_id text NOT NULL,
  sku text NOT NULL,
  qty integer NOT NULL,
  status text NOT NULL,
  reason text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (sid, channel, order_id)
);
CREATE TABLE IF NOT EXISTS webhook_events (
  sid text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  event_id text NOT NULL,
  channel text NOT NULL,
  PRIMARY KEY (sid, event_id)
);
CREATE TABLE IF NOT EXISTS audit (
  id bigserial PRIMARY KEY,
  sid text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  at timestamptz NOT NULL DEFAULT now(),
  kind text NOT NULL,
  detail text NOT NULL
);
"""

_lock = threading.Lock()
_pool: ConnectionPool | None = None


def pool() -> ConnectionPool:
    global _pool
    with _lock:
        if _pool is None:
            p = ConnectionPool(
                config.database_url(),
                min_size=1,
                max_size=12,
                kwargs={"row_factory": dict_row},
                open=True,
            )
            p.wait(timeout=30)
            _pool = p
    return _pool


def close() -> None:
    global _pool
    with _lock:
        if _pool is not None:
            _pool.close()
            _pool = None


def init_schema() -> None:
    with pool().connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(7301)")
        conn.execute(SCHEMA)


def wipe_all() -> None:
    with pool().connection() as conn:
        conn.execute("DELETE FROM sessions")


def audit(conn, sid: str, kind: str, detail: str) -> None:
    conn.execute(
        "INSERT INTO audit (sid, kind, detail) VALUES (%s, %s, %s)", (sid, kind, detail)
    )
