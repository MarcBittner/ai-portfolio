import os
import tempfile
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import desk, note
from .store import Full, Store

HERE = Path(__file__).parent
MAX_PASTE = 60_000
GONE = "This copy is gone. The page rebuilds it from your browser."


def _fresh_store() -> Store:
    path = Path(tempfile.gettempdir()) / f"airledger-{os.getpid()}.db"
    for old in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
        old.unlink(missing_ok=True)
    return Store(str(path))


store = _fresh_store()
app = FastAPI(title="TV airing restatement ledger")


class NextStep(BaseModel):
    next: int = Field(ge=0, le=100)


class PasteStep(BaseModel):
    paste: str = Field(min_length=1, max_length=MAX_PASTE)


class SendStep(BaseModel):
    send: Literal[True]


class Start(BaseModel):
    started: Literal["sample", "empty"] = "sample"
    steps: list[NextStep | PasteStep | SendStep] = Field(default=[], max_length=desk.MAX_KEPT)


class Send(BaseModel):
    seq: int


class Replay(BaseModel):
    orders: Annotated[int, Field(ge=1, le=200)] = 100


@app.exception_handler(desk.Refused)
@app.exception_handler(Full)
async def refused(_: Request, e: Exception):
    return JSONResponse({"detail": str(e)}, 409)


@app.exception_handler(RequestValidationError)
async def unreadable(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    if first["type"] == "string_too_long":
        return JSONResponse({"detail": f"That is too long. The limit is {MAX_PASTE:,} characters at a time."}, 422)
    return JSONResponse({"detail": f"{first['loc'][-1]}: {first['msg']}"}, 422)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST" and "content-length" not in request.headers:
        return JSONResponse({"detail": "The request does not say its length."}, 411)
    if int(request.headers.get("content-length") or 0) > 2_000_000:
        return JSONResponse({"detail": "That is too much for one request."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache" if request.url.path.startswith("/static") else "private, no-store"
    return response


@app.exception_handler(desk.Gone)
async def gone(_: Request, __: Exception):
    return JSONResponse({"detail": GONE}, 404)


def _known(w: str) -> None:
    if not store.exists(w):
        raise desk.Gone


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/workspaces")
def start(body: Start):
    return desk.view(store, desk.start(store, body.started, [s.model_dump() for s in body.steps]))


@app.get("/api/workspaces/{w}")
def look(w: str, base: int | None = None):
    _known(w)
    return desk.view(store, w, base)


@app.post("/api/workspaces/{w}/next")
def deliver_next(w: str, body: NextStep, base: int | None = None):
    _known(w)
    desk.deliver_next(store, w, body.next)
    return desk.view(store, w, base)


@app.post("/api/workspaces/{w}/messages")
def paste(w: str, body: PasteStep, base: int | None = None):
    _known(w)
    return {"outcome": desk.paste(store, w, body.paste), "view": desk.view(store, w, base)}


@app.post("/api/workspaces/{w}/reports")
def send(w: str, body: Send, base: int | None = None):
    _known(w)
    desk.send(store, w, body.seq)
    return desk.view(store, w, base)


@app.post("/api/workspaces/{w}/replay")
def replay(w: str, body: Replay):
    _known(w)
    return desk.replay(store, w, body.orders)


@app.post("/api/workspaces/{w}/note")
async def client_note(w: str, base: int | None = None):
    await run_in_threadpool(_known, w)
    view = await run_in_threadpool(desk.view, store, w, base)
    if not view["base"]:
        raise HTTPException(409, "There is no earlier version to explain a change from.")
    facts = note.facts(view)
    if not facts["changes"]:
        raise HTTPException(409, "No amount has changed since that version, so there is nothing to explain.")
    return await note.write(facts)


@app.get("/api/query", response_class=PlainTextResponse)
def query():
    return (HERE / "winners.sql").read_text()


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


@app.get("/{path:path}", include_in_schema=False)
def page(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "There is no such address.")
    return FileResponse(HERE / "static" / "index.html", 200 if not path else 404)
