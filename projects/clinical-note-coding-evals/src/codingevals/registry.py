"""Run registry and promotion state in SQLite under DATA_DIR (the container's /tmp)."""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import time
from pathlib import Path

from .extract import PRODUCTION_DEFAULT


def _path() -> Path:
    return Path(os.environ.get("DATA_DIR") or tempfile.gettempdir()) / "codingevals.db"


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(_path())
    con.execute("create table if not exists kv(k text primary key, v text)")
    con.execute("create table if not exists runs(id integer primary key, ts real, version text, kind text, body text)")
    con.execute("create table if not exists added(cluster text primary key, ts real, case_json text)")
    return con


def production() -> str:
    with _db() as con:
        row = con.execute("select v from kv where k='production'").fetchone()
    return row[0] if row else PRODUCTION_DEFAULT


def set_production(version: str) -> None:
    with _db() as con:
        con.execute("insert or replace into kv values('production', ?)", (version,))


def record(version: str, kind: str, body: dict) -> int:
    with _db() as con:
        cur = con.execute("insert into runs(ts, version, kind, body) values(?,?,?,?)", (time.time(), version, kind, json.dumps(body)))
        return int(cur.lastrowid or 0)


def history(limit: int = 12) -> list[dict]:
    with _db() as con:
        rows = con.execute("select id, ts, version, kind, body from runs order by id desc limit ?", (limit,)).fetchall()
    return [{"id": i, "ts": ts, "version": v, "kind": k, **json.loads(b)} for i, ts, v, k, b in rows]


def add_case(cluster: str, case: dict) -> dict:
    with _db() as con:
        row = con.execute("select case_json from added where cluster=?", (cluster,)).fetchone()
        if row:
            return {**json.loads(row[0]), "already": True}
        con.execute("insert into added values(?,?,?)", (cluster, time.time(), json.dumps(case)))
    return {**case, "already": False}


def added_cases() -> list[dict]:
    with _db() as con:
        rows = con.execute("select case_json from added order by ts").fetchall()
    return [{**json.loads(r[0]), "added": True} for r in rows]


def reset() -> None:
    with _db() as con:
        for t in ("kv", "runs", "added"):
            con.execute(f"delete from {t}")
