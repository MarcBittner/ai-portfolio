"""API and page."""

import os
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import desk, fix

HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
MAX_BODY = 1_500_000
desk.prepare()
app = FastAPI(title="Claim resend safety desk", docs_url=None, redoc_url=None, openapi_url=None)


class Snapshot(BaseModel):
    now: str = Field(max_length=20)
    claims: list[dict] = Field(max_length=100)
    files: list[dict] = Field(max_length=desk.MAX_FILES)
    log: list[dict] = Field(max_length=60)


class Send(BaseModel):
    line: Literal["answers", "lost_reply", "lost_file"] = "answers"
    ids: list[str] | None = Field(default=None, max_length=100)


class Move(BaseModel):
    hours: int = Field(ge=1, le=240)


class Change(BaseModel):
    field: str = Field(max_length=20)
    value: str = Field(max_length=40)


class Own(BaseModel):
    text: str = Field(max_length=1_000_000)
    now: datetime
    limit_days: int = Field(ge=1, le=1000)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"detail": "This is too long to read in one go."}, 413)
    response = await call_next(request)
    response.headers.update(HEADERS)
    hashed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    field = str(e.errors()[0]["loc"][-1])
    text = {"text": "The files are longer than 1,000,000 characters.", "now": "Give the date and time as in 2026-03-09 08:00.", "limit_days": "The filing limit lies between 1 and 1,000 days."}
    return JSONResponse({"detail": text.get(field, "The request could not be read.")}, 422)


@app.exception_handler(desk.Refused)
async def refused(_: Request, e: desk.Refused):
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(desk.Gone)
async def gone(_: Request, __: desk.Gone):
    return JSONResponse({"detail": "This desk is not on the server any more."}, 404)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/desks")
def start() -> dict:
    return desk.new()


@app.post("/api/desks/restore")
def restore(s: Snapshot) -> dict:
    return desk.restore(s.model_dump())


@app.get("/api/desks/{key}")
def look(key: str) -> dict:
    return desk.look(key)


@app.post("/api/desks/{key}/ask")
def ask(key: str) -> dict:
    return desk.ask(key)


@app.post("/api/desks/{key}/send")
def send(key: str, s: Send) -> dict:
    return desk.send(key, s.line, s.ids)


@app.post("/api/desks/{key}/clock")
def clock(key: str, m: Move) -> dict:
    return desk.move(key, m.hours)


@app.post("/api/desks/{key}/claims/{claim}")
def change(key: str, claim: str, c: Change) -> dict:
    return desk.change(key, claim, c.field, c.value)


@app.post("/api/desks/{key}/claims/{claim}/suggest")
def suggest(key: str, claim: str) -> dict:
    c, r = desk.claim_of(key, claim)
    return fix.suggest(c, r, desk.sample.NOW.date())


@app.post("/api/own")
def own(o: Own) -> dict:
    return desk.own(o.text, o.now.replace(tzinfo=None), o.limit_days)


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="page")
