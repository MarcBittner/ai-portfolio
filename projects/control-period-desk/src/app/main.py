"""One in-memory database per visitor, found by a cookie. Nothing a visitor sends is run."""

import secrets
import threading
from collections import OrderedDict
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import controls, data, report

app = FastAPI(title="Control period desk", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"
MAX_VISITORS = 150
MAX_DECISIONS = 300
visitors: OrderedDict = OrderedDict()
lock = threading.Lock()


def fresh():
    db = data.build()
    for c in controls.CONTROLS:
        controls.run(db, c[0])
    return db


def visitor(request: Request, response: Response):
    with lock:
        sid = request.cookies.get("sid", "")
        if sid not in visitors:
            sid = secrets.token_urlsafe(18)
            visitors[sid] = fresh()
            response.set_cookie("sid", sid, httponly=True, samesite="lax", max_age=86400)
            while len(visitors) > MAX_VISITORS:
                visitors.popitem(last=False)
        visitors.move_to_end(sid)
        request.state.sid = sid
        yield visitors[sid]


def with_cookie(out: Response, response: Response) -> Response:
    out.raw_headers += [h for h in response.raw_headers if h[0] == b"set-cookie"]
    return out


@app.middleware("http")
async def no_store(request: Request, call_next):
    out = await call_next(request)
    out.headers["Cache-Control"] = "private, no-store"
    out.headers["Cloudflare-CDN-Cache-Control"] = "no-store"
    return out


def refuse(field: str, message: str, status: int = 422):
    return JSONResponse({"error": message, "field": field}, status_code=status)


@app.exception_handler(RequestValidationError)
async def bad_input(_, exc):
    e = exc.errors()[0]
    return refuse(str(e["loc"][-1]), e["msg"])


class Item(BaseModel):
    control: str = Field(max_length=10)
    key: str = Field(max_length=80)


class Decision(Item):
    kind: Literal["own", "accept"]
    owner: str = Field("", max_length=60)
    note: str = Field("", max_length=300)
    until: date


class Run(BaseModel):
    control: str = Field(max_length=10)


def known(db, item: Item):
    return db.execute("select end_day from exceptions where control=? and key=?", (item.control, item.key)).fetchone()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state(db=Depends(visitor)):
    return report.state(db)


@app.post("/api/decide")
def decide(d: Decision, response: Response, db=Depends(visitor)):
    if not known(db, d):
        return with_cookie(refuse("key", "No such exception.", 404), response)
    today = data.TODAY
    if d.kind == "own":
        if len(d.owner.strip()) < 2:
            return with_cookie(refuse("owner", "Name the owner."), response)
        if not today <= d.until <= today + timedelta(days=365):
            return with_cookie(refuse("until", f"The due date must be from {today} to one year after."), response)
    else:
        if len(d.note.strip()) < 10:
            return with_cookie(refuse("note", "Give the reason for accepting the risk (10 characters or more)."), response)
        if not today < d.until <= today + timedelta(days=365):
            return with_cookie(refuse("until", f"An accepted risk ends after {today} and within a year."), response)
    if db.execute("select count(*) from decisions").fetchone()[0] >= MAX_DECISIONS:
        return with_cookie(refuse("kind", "This copy holds no more decisions. Press Start over.", 409), response)
    db.execute("insert into decisions values(null,?,?,?,?,?,?,?)",
               (d.control, d.key, d.kind, d.owner.strip(), d.note.strip(), d.until.isoformat(), today.isoformat()))
    db.commit()
    return report.state(db)


@app.post("/api/fix")
def fix(item: Item, response: Response, db=Depends(visitor)):
    row = known(db, item)
    if not row:
        return with_cookie(refuse("key", "No such exception.", 404), response)
    if row["end_day"] is not None or db.execute("select 1 from fixes where control=? and key=?", (item.control, item.key)).fetchone():
        return with_cookie(refuse("key", "This one is already fixed.", 409), response)
    controls.fix(db, item.control, item.key)
    return report.state(db)


@app.post("/api/run")
def run(r: Run, response: Response, db=Depends(visitor)):
    if r.control not in controls.BY_ID:
        return with_cookie(refuse("control", "No such control.", 404), response)
    if db.execute("select count(*) from runs").fetchone()[0] >= 2000:
        return with_cookie(refuse("control", "This copy holds no more test runs. Press Start over.", 409), response)
    controls.run(db, r.control)
    return report.state(db)


@app.post("/api/reset")
def reset(request: Request, db=Depends(visitor)):
    visitors[request.state.sid] = db = fresh()
    return report.state(db)


@app.get("/board")
def board(response: Response, download: bool = False, db=Depends(visitor)):
    headers = {"Content-Disposition": 'attachment; filename="board-summary.html"'} if download else {}
    return with_cookie(HTMLResponse(report.board(db), headers=headers), response)


@app.get("/api/evidence-pack")
def evidence(response: Response, db=Depends(visitor)):
    return with_cookie(Response(report.pack(db), media_type="application/zip",
                                headers={"Content-Disposition": 'attachment; filename="evidence-pack.zip"'}), response)


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
