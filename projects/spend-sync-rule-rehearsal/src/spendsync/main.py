"""Every request carries the whole book, so the server keeps nothing between visitors or restarts."""
import asyncio
import os
import threading
import time
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from starlette.exceptions import HTTPException

from . import files
from .engine import corrections, post, replay, summary
from .model import Book, Line, Strict
from .sample import sample
from .suggest import suggest

MAX_BODY = 4_000_000
BIG_BODY = 200_000
"""From this size on, months are parsed and worked out one at a time. Several at once need more memory than the container has."""
MODEL_CALLS_PER_HOUR = 60
working = threading.Semaphore(2)
calls: list[float] = []
calls_lock = threading.Lock()


class Send(Strict):
    book: Book
    before: Annotated[list[Line], Field(max_length=9000)] | None = None
    """The ledger as it was when the batch was first sent. Sending again repeats that batch, not a new one."""
    drop: bool = False


class Files(Strict):
    book: Book
    cards: str = ""
    bookings: str = ""
    people: str = ""
    ledger: str = ""


def may_ask() -> bool:
    """One shared limit, so that a public page cannot run up a bill."""
    with calls_lock:
        now = time.monotonic()
        calls[:] = [t for t in calls if now - t < 3600]
        if len(calls) >= MODEL_CALLS_PER_HOUR:
            return False
        calls.append(now)
        return True


class TooBig:
    """Stops reading a body at the limit, whatever its header says, and lets big ones through one at a time."""

    def __init__(self, inner):
        self.inner = inner
        self.one_big = asyncio.Semaphore(1)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.inner(scope, receive, send)
        parts, size, more = [], 0, True
        while more:
            m = await receive()
            if m["type"] != "http.request":
                return None
            parts.append(m.get("body", b""))
            size += len(parts[-1])
            more = m.get("more_body", False)
            if size > MAX_BODY:
                return await JSONResponse({"problems": ["This is too large. The limit is 4 MB."]}, 413)(scope, receive, send)
        sent = False

        async def replay_body():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": b"".join(parts), "more_body": False}
        if size < BIG_BODY:
            return await self.inner(scope, replay_body, send)
        async with self.one_big:
            return await self.inner(scope, replay_body, send)


def create_app(dist: Path) -> FastAPI:
    app = FastAPI(title="Spend sync rule rehearsal")
    app.add_middleware(TooBig)

    @app.exception_handler(files.FileError)
    def file_error(_: Request, e: files.FileError):
        return JSONResponse({"problems": e.problems}, 422)

    @app.exception_handler(RequestValidationError)
    def bad_input(_: Request, e: RequestValidationError):
        problems = []
        for x in e.errors()[:8]:
            where = " > ".join(str(p) for p in x["loc"][1:] if p != "book")
            problems.append(f"{where + ': ' if where else ''}{x['msg'].removeprefix('Value error, ')}")
        return JSONResponse({"problems": problems}, 422)

    @app.exception_handler(404)
    def not_found(request: Request, _: HTTPException):
        if request.method == "GET" and not request.url.path.startswith(("/api/", "/assets/")):
            return RedirectResponse("/")
        return JSONResponse({"problems": ["There is nothing at this address."]}, 404)

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/api/sample")
    def get_sample():
        return sample()

    @app.post("/api/rehearse")
    def post_rehearse(book: Book):
        with working:
            return summary(book)

    @app.post("/api/post")
    def post_post(send: Send):
        with working:
            origin = send.book if send.before is None else send.book.model_copy(update={"ledger": send.before})
            state = summary(origin)
            if not state["ready"]:
                return JSONResponse({"problems": ["The draft rules still leave something wrong, so nothing was posted."]}, 409)
            entries = corrections(origin, replay(origin, origin.draft))
            return post(send.book, entries, "correction", len(entries) // 2 if send.drop else None)

    @app.post("/api/suggest")
    def post_suggest(book: Book):
        return suggest(book, may_ask=may_ask)

    @app.post("/api/files/read")
    def post_read(sent: Files):
        with working:
            return files.read({k: getattr(sent, k) for k in files.COLUMNS}, sent.book)

    @app.post("/api/files/write")
    def post_write(book: Book):
        return files.write(book)

    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app(Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist")))
