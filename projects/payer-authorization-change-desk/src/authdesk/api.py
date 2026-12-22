import hashlib
import json
import os
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Connection, text

from . import db, feed

engine = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global engine
    engine = db.engine_for()
    with engine.begin() as conn:
        db.reset(conn)
    yield
    engine.dispose()


app = FastAPI(title="Payer authorization change desk", lifespan=lifespan)


class AuthorizationV1(BaseModel):
    """Contract that existing consumers depend on. It does not change when the schema or the payer does."""

    model_config = ConfigDict(extra="forbid")

    auth_number: str
    member_id: str
    cpt: str
    status: Literal["approved", "pended", "denied"]
    units_remaining: int
    valid_to: date


def tx():
    conn = engine.connect()
    trans = conn.begin()
    # One writer at a time: a migration step must not interleave with another visitor's request.
    conn.execute(text("SELECT pg_advisory_xact_lock(7)"))
    return conn, trans


def run(fn):
    conn, trans = tx()
    try:
        out = fn(conn)
        trans.commit()
        return out
    except Exception:
        trans.rollback()
        raise
    finally:
        conn.close()


def v1_rows(conn: Connection) -> list[AuthorizationV1]:
    remaining = db.remaining_sql(db.revision(conn))
    rows = conn.execute(
        text(
            f"SELECT a.auth_number, a.member_id, a.cpt, a.status, {remaining} AS units_remaining, a.valid_to "
            "FROM authorizations a ORDER BY a.auth_number"
        )
    ).mappings()
    return [AuthorizationV1(**r) for r in rows]


def fingerprint(conn: Connection) -> str:
    body = json.dumps([r.model_dump(mode="json") for r in v1_rows(conn)], sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()[:12]


def worklist(conn: Connection) -> list[dict]:
    remaining = db.remaining_sql(db.revision(conn))
    sql = f"""
    SELECT v.id, v.visit_date, v.service, v.cpt, m.member_id, m.name, a.auth_number, a.status,
           {remaining} AS units_remaining, a.valid_to,
           CASE WHEN a.auth_number IS NULL THEN 'No authorization'
                WHEN a.status = 'denied' THEN 'Denied'
                WHEN a.status = 'pended' THEN 'Pending at payer'
                WHEN a.valid_to < v.visit_date THEN 'Expires before visit'
                WHEN {remaining} <= 0 THEN 'No units left'
                ELSE 'Ready' END AS state
    FROM visits v
    JOIN members m USING (member_id)
    LEFT JOIN LATERAL (
        SELECT * FROM authorizations x WHERE x.member_id = v.member_id AND x.cpt = v.cpt
        ORDER BY x.valid_to DESC, x.auth_number DESC LIMIT 1
    ) a ON true
    WHERE NOT v.completed
    ORDER BY v.visit_date, v.id
    """
    out = []
    for r in conn.execute(text(sql)).mappings():
        row = dict(r)
        first, last = row.pop("name").split(" ", 1)
        row["patient"] = f"{first[0]}. {last[0]}."
        out.append(row)
    return out


def state(conn: Connection) -> dict:
    return {
        "today": db.TODAY,
        "worklist": worklist(conn),
        "quarantine": [
            dict(r) for r in conn.execute(text("SELECT * FROM feed_quarantine ORDER BY auth_number")).mappings()
        ],
        "revision": db.revision(conn),
        "pending_backfill": db.pending_backfill(conn),
        "authorizations": len(v1_rows(conn)),
        "fingerprint": fingerprint(conn),
        "audit": [
            dict(r)
            for r in conn.execute(text("SELECT at, action, detail FROM audit_log ORDER BY id DESC LIMIT 12")).mappings()
        ],
    }


@app.get("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"ok": True}


@app.get("/api/state")
def get_state():
    return run(state)


@app.get("/api/v1/authorizations", response_model=list[AuthorizationV1])
def get_v1():
    return run(v1_rows)


@app.get("/api/visits/{visit_id}")
def get_visit(visit_id: int):
    def go(conn):
        row = next((r for r in worklist(conn) if r["id"] == visit_id), None)
        if not row:
            raise HTTPException(404, "No such upcoming visit")
        name = conn.execute(
            text("SELECT name FROM members WHERE member_id = :m"), {"m": row["member_id"]}
        ).scalar_one()
        db.audit(conn, "patient opened", f"visit {visit_id}, member {row['member_id']}")
        return {**row, "patient": name}

    return run(go)


class Load(BaseModel):
    adapter: bool


@app.post("/api/feed")
def post_feed(body: Load):
    return run(lambda conn: feed.load(conn, body.adapter))


@app.post("/api/schema/{step}")
def post_schema(step: Literal["expand", "backfill", "contract"]):
    def go(conn):
        rev = db.revision(conn)
        need = {"expand": "0001", "backfill": "0002", "contract": "0002"}[step]
        if rev != need:
            raise HTTPException(409, f"'{step}' runs at revision {need}; the database is at {rev}")
        before = fingerprint(conn)
        if step == "expand":
            db.migrate(conn, "0002")
            message = "Added units_approved and units_used. Old column kept."
        elif step == "backfill":
            n = db.backfill(conn)
            message = f"Backfilled {n} rows. {db.pending_backfill(conn)} to go."
        else:
            left = db.pending_backfill(conn)
            if left:
                raise HTTPException(409, f"Refused: {left} rows are not backfilled, dropping the column would lose units")
            db.migrate(conn, "0003")
            message = "Dropped units_remaining."
        same = before == fingerprint(conn)
        if not same:
            raise HTTPException(500, "Old consumer response changed; step rolled back")
        message += f" Old consumer response unchanged ({before})."
        db.audit(conn, f"schema {step}", message)
        return {"message": message}

    return run(go)


@app.post("/api/reset")
def post_reset():
    run(db.reset)
    return {"ok": True}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
