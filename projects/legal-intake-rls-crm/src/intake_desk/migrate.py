"""Minimal migration runner: ordered files, checksums, per-step timing, optional no-transaction steps and batch loops."""
from __future__ import annotations

import hashlib
import re
import threading
import time
from pathlib import Path

import psycopg

from .pg import Db

DIR = Path(__file__).parent / "migrations"
HELD = {4, 5}
LOCK = threading.Lock()

DDL = """
create table if not exists schema_migrations (
  version int primary key, name text not null, checksum text not null,
  applied_at timestamptz not null default now(), duration_ms int not null, steps jsonb not null default '[]');
"""


class Drift(RuntimeError):
    pass


def _files() -> list[dict]:
    out = []
    for p in sorted(DIR.glob("[0-9]*.sql")):
        if p.name.endswith(".down.sql"):
            continue
        m = re.match(r"(\d+)_(.+)\.sql$", p.name)
        down = p.with_name(p.name[:-4] + ".down.sql")
        text = p.read_text()
        out.append({"version": int(m.group(1)), "name": m.group(2), "file": p.name, "sql": text,
                    "checksum": hashlib.sha256(text.encode()).hexdigest()[:16],
                    "down": down.read_text() if down.exists() else None})
    return out


def parse(text: str) -> tuple[bool, list[dict]]:
    """Split a file into steps. '-- step: title' starts a step; '-- repeat' on the next line loops it to zero rows."""
    no_tx = "-- migrate:no-transaction" in text
    steps: list[dict] = []
    cur = {"title": "run", "repeat": False, "sql": []}
    for line in text.splitlines():
        if line.startswith("-- step:"):
            if "".join(cur["sql"]).strip():
                steps.append(cur)
            cur = {"title": line[8:].strip(), "repeat": False, "sql": []}
        elif line.strip() == "-- repeat":
            cur["repeat"] = True
        elif not line.startswith("--"):
            cur["sql"].append(line + "\n")
    if "".join(cur["sql"]).strip():
        steps.append(cur)
    return no_tx, [{"title": s["title"], "repeat": s["repeat"], "sql": "".join(s["sql"]).strip()} for s in steps]


def _run_sql(db: Db, sql: str, no_tx: bool, steps_out: list[dict], read_probe=None) -> None:
    _, steps = parse(sql)
    kw = {"autocommit": True}
    with psycopg.connect(db.cluster.dsn(db.cluster.ext["user"] if db.cluster.ext else "demo"), **kw) as c:
        c.execute("set lock_timeout = '3s'")
        if not no_tx:
            c.execute("begin")
        for st in steps:
            t0 = time.perf_counter()
            rows = 0
            batches = 0
            while True:
                cur = c.execute(st["sql"])
                batches += 1
                rows += max(cur.rowcount, 0)
                if not st["repeat"] or cur.rowcount <= 0:
                    break
            steps_out.append({"title": st["title"], "sql": st["sql"], "ms": round((time.perf_counter() - t0) * 1000, 1),
                              "rows": rows, "batches": batches})
        if not no_tx:
            c.execute("commit")


def ensure(db: Db) -> None:
    db.admin_exec(DDL)


def status(db: Db) -> list[dict]:
    ensure(db)
    applied = {r["version"]: r for r in db.admin_rows("select * from schema_migrations")}
    out = []
    for f in _files():
        a = applied.get(f["version"])
        drift = bool(a and a["checksum"] != f["checksum"])
        out.append({"version": f["version"], "name": f["name"], "file": f["file"], "checksum": f["checksum"],
                    "applied": bool(a), "applied_at": a["applied_at"].isoformat() if a else None,
                    "duration_ms": a["duration_ms"] if a else None, "steps": a["steps"] if a else [],
                    "drift": drift, "has_down": f["down"] is not None, "sql": f["sql"], "down_sql": f["down"],
                    "held": f["version"] in HELD})
    return out


def apply_one(db: Db, version: int, steps_out: list[dict] | None = None) -> dict:
    ensure(db)
    f = next(x for x in _files() if x["version"] == version)
    prev = db.admin_rows("select checksum from schema_migrations where version = %s", version)
    if prev:
        if prev[0]["checksum"] != f["checksum"]:
            raise Drift(f"migration {version} was edited after it was applied")
        return {"version": version, "skipped": True, "steps": []}
    no_tx, _ = parse(f["sql"])
    steps: list[dict] = steps_out if steps_out is not None else []
    t0 = time.perf_counter()
    _run_sql(db, f["sql"], no_tx, steps)
    ms = int((time.perf_counter() - t0) * 1000)
    import json
    db.admin_exec("insert into schema_migrations (version, name, checksum, duration_ms, steps) values (%s,%s,%s,%s,%s)",
                  version, f["name"], f["checksum"], ms, json.dumps([{k: s[k] for k in ("title", "ms", "rows", "batches")} for s in steps]))
    return {"version": version, "skipped": False, "ms": ms, "steps": steps}


def rollback_one(db: Db, version: int) -> dict:
    f = next(x for x in _files() if x["version"] == version)
    if not f["down"]:
        raise ValueError("this migration has no down file")
    if not db.admin_rows("select 1 from schema_migrations where version = %s", version):
        return {"version": version, "skipped": True, "steps": []}
    steps: list[dict] = []
    t0 = time.perf_counter()
    no_tx, _ = parse(f["down"])
    _run_sql(db, f["down"], no_tx, steps)
    db.admin_exec("delete from schema_migrations where version = %s", version)
    return {"version": version, "skipped": False, "ms": int((time.perf_counter() - t0) * 1000), "steps": steps}


def apply_startup(db: Db) -> None:
    """Applies everything except the migrations held back for the live walkthrough."""
    for f in _files():
        if f["version"] not in HELD:
            apply_one(db, f["version"])
