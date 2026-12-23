import json
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, db, feed, ledger, rules, service

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Aircraft build traceability")


@app.exception_handler(service.Refused)
def refused(_: Request, e: service.Refused):
    return JSONResponse({"detail": str(e)}, status_code=409)


@app.exception_handler(KeyError)
def missing(_: Request, e: KeyError):
    return JSONResponse({"detail": f"Not found: {e.args[0]}"}, status_code=404)


class Who(BaseModel):
    badge: str = Field(min_length=1, max_length=20)


class Install(Who):
    lot: str = Field(min_length=1, max_length=20)


class Sign(Who):
    value: float | None = Field(default=None, ge=0, le=1000)


class Disposition(Who):
    choice: Literal["rework", "use_as_is"]
    reason: str = Field(max_length=300)


def rows(c, sql: str, *args) -> list[dict]:
    return [dict(r) for r in c.execute(sql, args)]


def unit_view(c, serial: str) -> dict:
    u = c.execute("SELECT * FROM units WHERE serial=?", (serial,)).fetchone()
    if not u:
        raise KeyError(serial)
    why = rules.blockers(c, serial)
    status = ("recall" if why else "released") if u["released_by"] else ("blocked" if why else "ready")
    return {
        "serial": serial, "released_by": u["released_by"], "status": status, "blockers": why,
        "installs": rows(c, "SELECT p.pn, p.name, p.rev AS required_rev, i.lot, l.rev, l.cert, l.status FROM parts p "
                            "LEFT JOIN installs i ON i.pn=p.pn AND i.serial=? LEFT JOIN lots l ON l.lot=i.lot "
                            "ORDER BY p.rowid", serial),
        "steps": rows(c, "SELECT seq, name, kind, lo, hi, value, signed_by FROM steps WHERE serial=? ORDER BY seq",
                      serial),
        "ncrs": rows(c, "SELECT * FROM ncrs WHERE serial=? ORDER BY id", serial),
    }


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM units LIMIT 1")
    return {"status": "ok"}


@app.get("/api/state")
def state() -> dict:
    with db.connect() as c:
        return {
            "people": service.PEOPLE,
            "units": [unit_view(c, r["serial"]) for r in c.execute("SELECT serial FROM units ORDER BY serial").fetchall()],
            "lots": [dict(r, used_in=service.where_used(c, r["lot"])) for r in
                     rows(c, "SELECT l.*, p.name FROM lots l JOIN parts p USING (pn) ORDER BY l.rowid")],
            "inbox": rows(c, "SELECT msg_id, status, attempts, note FROM inbox ORDER BY rowid"),
            "deliveries_left": len(feed.DELIVERIES) - c.execute(
                "SELECT COUNT(*) FROM events WHERE action='delivery'").fetchone()[0],
            "events": [dict(r, detail=json.loads(r["detail"])) for r in
                       rows(c, "SELECT seq, at, actor, action, serial, detail, hash FROM events ORDER BY seq DESC")],
        }


@app.post("/api/units/{serial}/install")
def install(serial: str, body: Install) -> dict:
    with db.connect() as c:
        service.install(c, serial, body.lot.strip().upper(), body.badge)
    return {"ok": True}


@app.post("/api/units/{serial}/steps/{seq}")
def sign(serial: str, seq: int, body: Sign) -> dict:
    with db.connect() as c:
        return service.sign(c, serial, seq, body.badge, body.value)


@app.post("/api/units/{serial}/release")
def release(serial: str, body: Who) -> dict:
    with db.connect() as c:
        service.release(c, serial, body.badge)
    return {"ok": True}


@app.get("/api/units/{serial}/record")
def record(serial: str) -> JSONResponse:
    with db.connect() as c:
        body = unit_view(c, serial)
        body["history"] = rows(c, "SELECT * FROM events WHERE serial=? ORDER BY seq", serial)
        body["chain"] = ledger.verify(c)
    return JSONResponse(body, headers={"content-disposition": f'attachment; filename="as-built-{serial}.json"'})


@app.post("/api/ncrs/{ncr_id}/disposition")
def disposition(ncr_id: int, body: Disposition) -> dict:
    with db.connect() as c:
        service.disposition(c, ncr_id, body.badge, body.choice, body.reason)
    return {"ok": True}


@app.post("/api/ncrs/{ncr_id}/draft")
def draft(ncr_id: int, request: Request) -> dict:
    with db.connect() as c:
        n = c.execute("SELECT n.*, s.name, s.lo, s.hi FROM ncrs n JOIN steps s USING (serial, seq) WHERE n.id=?",
                      (ncr_id,)).fetchone()
    if not n:
        raise KeyError(f"NCR-{ncr_id}")
    visitor = request.client.host if request.client else ""
    return ai.describe(n["serial"], f"step {n['seq']} {n['name']}", n["value"], n["lo"], n["hi"], n["opened_by"], visitor)


@app.post("/api/lots/{lot}/quarantine")
def quarantine(lot: str, body: Who) -> dict:
    with db.connect() as c:
        service.quarantine(c, lot, body.badge)
    return {"ok": True}


@app.post("/api/feed/next")
def feed_next() -> dict:
    with db.connect() as c:
        return {"result": feed.deliver_next(c)}


@app.post("/api/feed/retry")
def feed_retry() -> dict:
    with db.connect() as c:
        return {"retried": feed.retry_failed(c)}


@app.get("/api/history/verify")
def verify() -> dict:
    with db.connect() as c:
        return ledger.verify(c)


@app.post("/api/history/tamper")
def tamper() -> dict:
    """Plays someone with database access who drops the guard and edits a torque value."""
    with db.connect() as c:
        e = c.execute("SELECT seq, detail FROM events WHERE action='ncr_opened' ORDER BY seq LIMIT 1").fetchone()
        if not e:
            return {"changed": None}
        detail = dict(json.loads(e["detail"]), value=9.0)
        guard = c.execute("SELECT sql FROM sqlite_master WHERE name='events_no_update'").fetchone()["sql"]
        c.execute("DROP TRIGGER events_no_update")
        c.execute("UPDATE events SET detail=? WHERE seq=?", (json.dumps(detail, sort_keys=True), e["seq"]))
        c.execute(guard)
    return {"changed": e["seq"]}


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"ok": True}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
