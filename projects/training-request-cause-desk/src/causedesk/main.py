import hashlib
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi import Request as Http
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine, model, notes, reply, sample, table

app = FastAPI(title="Training request cause desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 2_000_000


class QueueIn(BaseModel):
    requests: list[engine.Request] = Field(max_length=20)
    settings: engine.Settings = engine.Settings()


class NotesIn(BaseModel):
    notes: str = Field(max_length=20_000)


class ChecksIn(BaseModel):
    csv: str = Field(max_length=150_000)
    sheet: str = Field(max_length=60_000)


class ReplyIn(BaseModel):
    request: engine.Request
    settings: engine.Settings = engine.Settings()


@app.middleware("http")
async def limit_body(request: Http, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is too much text for one request"}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def plain_words(_: Http, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(x) for x in first["loc"] if x not in ("body", "requests", "request") and not isinstance(x, int))
    return JSONResponse({"detail": f"{where}: {first['msg']}" if where else first["msg"]}, 422)


@app.exception_handler(table.BadTable)
async def bad_table(_: Http, e: table.BadTable):
    return JSONResponse({"detail": str(e)}, 422)


def visitor(request: Http) -> str:
    address = request.headers.get("x-forwarded-for", "").split(",")[0] or (request.client.host if request.client else "")
    return hashlib.sha256(address.encode()).hexdigest()[:16]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return sample.build() | {"settings": engine.Settings(), "model": model.connected() is not None}


@app.post("/api/queue")
def post_queue(body: QueueIn) -> engine.Queue:
    ids = [r.id for r in body.requests]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "Two requests have the same id")
    return engine.queue(body.requests, body.settings)


@app.post("/api/notes")
def read_notes(body: NotesIn, request: Http) -> notes.Reading:
    if not body.notes.strip():
        raise HTTPException(422, "Paste interview notes first")
    return notes.read(body.notes, visitor(request))


@app.post("/api/checks")
def post_checks(body: ChecksIn) -> dict:
    return {"csv": table.add_checks(body.csv, body.sheet)}


@app.post("/api/reply")
def write_reply(body: ReplyIn, request: Http) -> reply.Reply:
    return reply.write(body.request, engine.assess(body.request, body.settings), visitor(request))


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
