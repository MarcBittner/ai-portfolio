from __future__ import annotations

import threading
from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from shopline import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (k text PRIMARY KEY, v text NOT NULL);
CREATE TABLE IF NOT EXISTS stations (
  station_id text PRIMARY KEY, process text NOT NULL, bay text NOT NULL, nominal_gas real NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
  job_id text PRIMARY KEY, name text NOT NULL, material text NOT NULL, started_on date NOT NULL
);
CREATE TABLE IF NOT EXISTS joints (
  joint_id text PRIMARY KEY, job_id text NOT NULL REFERENCES jobs, station_id text NOT NULL REFERENCES stations,
  welder text NOT NULL, passes integer NOT NULL, started_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS inspections (
  joint_id text PRIMARY KEY REFERENCES joints, inspected_at timestamptz NOT NULL,
  method text NOT NULL, result text NOT NULL
);
CREATE TABLE IF NOT EXISTS samples (
  joint_id text NOT NULL, pass_no smallint NOT NULL, ts timestamptz NOT NULL, station_id text NOT NULL,
  amps real NOT NULL, volts real NOT NULL, wfs real NOT NULL, travel real NOT NULL, gas_lpm real NOT NULL
);
CREATE TABLE IF NOT EXISTS samples_naive (LIKE samples);

CREATE TABLE IF NOT EXISTS sessions (
  sid text PRIMARY KEY,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen timestamptz NOT NULL DEFAULT now(),
  sim_now timestamptz NOT NULL,
  faults jsonb NOT NULL DEFAULT '{}',
  adapters jsonb NOT NULL DEFAULT '[]',
  sim_running boolean NOT NULL DEFAULT false,
  run_no integer NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS live_samples (
  sid text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  device_id text NOT NULL, seq integer NOT NULL, ts timestamptz NOT NULL,
  joint_id text NOT NULL, pass_no smallint NOT NULL,
  amps real NOT NULL, volts real NOT NULL, wfs real NOT NULL, travel real NOT NULL, gas_lpm real NOT NULL,
  schema_version smallint NOT NULL DEFAULT 1,
  PRIMARY KEY (sid, device_id, seq)
);
CREATE TABLE IF NOT EXISTS device_counters (
  sid text NOT NULL REFERENCES sessions ON DELETE CASCADE, device_id text NOT NULL,
  received integer NOT NULL DEFAULT 0, duplicates integer NOT NULL DEFAULT 0,
  late integer NOT NULL DEFAULT 0, high_seq integer NOT NULL DEFAULT 0,
  PRIMARY KEY (sid, device_id)
);
CREATE TABLE IF NOT EXISTS dead_letter (
  id bigserial PRIMARY KEY, sid text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  device_id text NOT NULL, seq integer, payload jsonb NOT NULL, reason text NOT NULL, code text NOT NULL,
  status text NOT NULL DEFAULT 'open', created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS dead_letter_sid ON dead_letter (sid, status);
CREATE TABLE IF NOT EXISTS datasets (
  id bigserial PRIMARY KEY, sid text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  version integer NOT NULL, hash text NOT NULL, n_rows integer NOT NULL, n_pos integer NOT NULL,
  n_pending integer NOT NULL, built_ms real NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS runs (
  id bigserial PRIMARY KEY, sid text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  dataset_id bigint NOT NULL REFERENCES datasets ON DELETE CASCADE, params jsonb NOT NULL,
  weights jsonb, metrics jsonb NOT NULL, tests jsonb NOT NULL, gate jsonb NOT NULL,
  status text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS audit (
  id bigserial PRIMARY KEY, sid text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  ts timestamptz NOT NULL DEFAULT now(), kind text NOT NULL, detail text NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_sid ON audit (sid, id);
"""

INDEXES_FAST = """
CREATE INDEX IF NOT EXISTS samples_joint ON samples (joint_id, ts);
CREATE INDEX IF NOT EXISTS samples_station_ts ON samples (station_id, ts);
"""

_pool: ConnectionPool | None = None
_lock = threading.Lock()


def pool() -> ConnectionPool:
    global _pool
    with _lock:
        if _pool is None:
            if not config.DATABASE_URL:
                raise RuntimeError("DATABASE_URL is not set")
            _pool = ConnectionPool(
                config.DATABASE_URL, min_size=2, max_size=12, kwargs={"row_factory": dict_row, "options": "-c timezone=UTC"},
                open=True,
            )
        return _pool


def close() -> None:
    global _pool
    with _lock:
        if _pool is not None:
            _pool.close()
            _pool = None


@contextmanager
def conn():
    with pool().connection() as c:
        yield c


def q(sql: str, params=None) -> list[dict]:
    with conn() as c, c.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall() if cur.description else []


def one(sql: str, params=None) -> dict | None:
    rows = q(sql, params)
    return rows[0] if rows else None


def init_schema() -> None:
    with conn() as c:
        c.execute("SELECT pg_advisory_xact_lock(7731)")
        c.execute(SCHEMA)
