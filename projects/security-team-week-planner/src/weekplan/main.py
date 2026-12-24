"""HTTP front. Nothing a visitor sends is stored: the browser holds the plan's input, the server only computes."""

import os
import threading
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .importer import BadTable, read
from .models import PlanRequest
from .notes import add_words, record
from .plan import hire_options, make_plan
from .sample import SAMPLE
from .solver import TooHard

MAX_BODY = 200_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
app = FastAPI(title="Security team week planner")
slots = threading.BoundedSemaphore(1)  # one solve can hold 60 MB, and the container has 256


class BodyLimit:
    """Counts the bytes that really arrive, because a chunked request has no length header."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD"):
            return await self.inner(scope, receive, send)
        body = b""
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            body += message.get("body", b"")
            if len(body) > MAX_BODY:
                return await JSONResponse({"detail": "That is more than 200 KB."}, 413)(scope, receive, send)
            if not message.get("more_body"):
                break
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        return await self.inner(scope, replay, send)


app.add_middleware(BodyLimit)


@contextmanager
def solving():
    if not slots.acquire(timeout=25):
        raise HTTPException(429, "Other visitors are planning right now. Try again in a moment.")
    try:
        yield
    except TooHard:
        raise HTTPException(422, "No plan was found in the time allowed. Use fewer weeks or fewer items.") from None
    finally:
        slots.release()


@app.exception_handler(RequestValidationError)
async def explain(_: Request, error: RequestValidationError) -> JSONResponse:
    lines = []
    for e in error.errors()[:8]:
        where = " ".join(str(p) for p in e["loc"] if p not in ("body", "setup"))
        text = e["msg"].removeprefix("Value error, ")
        lines.append(f"{where}: {text}" if where else text)
    return JSONResponse({"detail": "; ".join(lines)}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample_setup() -> dict:
    return SAMPLE


@app.post("/api/plan")
def plan(request: PlanRequest) -> dict:
    with solving():
        out = add_words(make_plan(request.setup, request.answers))
    out["record"] = record(request.setup, request.answers, out)
    return out


@app.post("/api/hire")
def hire(request: PlanRequest) -> dict:
    with solving():
        return {"options": hire_options(request.setup, request.answers)}


class Table(BaseModel):
    text: str


@app.post("/api/import")
def import_table(table: Table) -> dict:
    try:
        return read(table.text)
    except BadTable as e:
        raise HTTPException(422, str(e)) from None


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
