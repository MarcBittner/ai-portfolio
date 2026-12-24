import os
import threading
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator
from starlette.exceptions import HTTPException

from .decide import TooSlow, evaluate
from .notes import reword, write_note
from .tables import COLUMNS, PARTS, SAME_VALUES, TableError, load, sample_tables

MAX_BODY = 400_000
SECONDS = 6
slots = threading.BoundedSemaphore(2)
model_slots = threading.BoundedSemaphore(3)
app = FastAPI(title="Shared RAG pattern desk")


class Part(BaseModel):
    mode: Literal["same", "team"]
    value: str | None = None


class Plan(BaseModel):
    rights: Part
    versions: Part
    passage: Part
    words: Part
    floor: Part
    changes: dict[str, dict[str, str]] = Field(default_factory=dict, max_length=8)

    @model_validator(mode="after")
    def known_values(self):
        for p in PARTS:
            part = getattr(self, p)
            if part.mode == "same" and part.value not in SAME_VALUES[p]:
                raise ValueError(f"{p} needs one of {', '.join(SAME_VALUES[p])}")
        for change in self.changes.values():
            for p, v in change.items():
                if v not in PARTS.get(p, []):
                    raise ValueError("unknown setting in changes")
        return self


class Ask(BaseModel):
    tables: dict[str, str] | None = None
    plan: Plan
    owner_hours: float = Field(5, ge=0, le=40)
    request_hours: float = Field(4, ge=0.5, le=40)


class NoteAsk(Ask):
    team: str


class BodyLimit:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.inner(scope, receive, send)
        body, more = b"", True
        while more:
            part = await receive()
            if part["type"] == "http.disconnect":
                return
            body += part.get("body", b"")
            more = part.get("more_body", False)
            if len(body) > MAX_BODY:
                answer = JSONResponse({"message": "Your tables are too large. Together they may hold 400 KB."}, 413)
                return await answer(scope, receive, send)
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.inner(scope, replay, send)


app.add_middleware(BodyLimit)


@app.exception_handler(TableError)
def table_error(_: Request, e: TableError):
    return JSONResponse({"table": e.table, "line": e.line, "message": e.message}, 422)


@app.exception_handler(TooSlow)
def too_slow(_: Request, e: TooSlow):
    return JSONResponse({"message": "This test took too long. Try again, or use fewer pages or questions."}, 422)


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, e: RequestValidationError):
    return JSONResponse({"message": f"The request could not be read: {e.errors()[0]['msg'][:200]}."}, 422)


@app.exception_handler(404)
def wrong_address(request: Request, e: HTTPException):
    path = request.url.path
    headers = {"Cache-Control": "private, no-store"}
    if path == "/" or path.startswith(("/api/", "/assets/")):
        return JSONResponse({"message": "There is nothing at this address."}, 404, headers=headers)
    return RedirectResponse("/", headers=headers)


def judge(ask: Ask) -> dict:
    if ask.tables is not None and (missing := set(COLUMNS) - set(ask.tables)):
        name = sorted(missing)[0]
        raise TableError(name, 1, f"The table {name} is missing.")
    with slots:
        data = load(ask.tables or sample_tables())
        data.deadline = time.monotonic() + SECONDS
        plan = ask.plan.model_dump()
        return evaluate(data, plan, ask.owner_hours, ask.request_hours)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return sample_tables()


@app.post("/api/evaluate")
def post_evaluate(ask: Ask):
    return judge(ask)


@app.post("/api/note")
def post_note(ask: NoteAsk):
    result = judge(ask)
    team = next((t for t in result["teams"] if t["team"] == ask.team), None)
    if team is None:
        return JSONResponse({"message": "That team is not in your tables."}, 422)
    changes = {p: v for p, v in ask.plan.changes.get(ask.team, {}).items()
               if p not in result["shared"] and v != team["ownSettings"][p]}
    note = write_note(result, team, changes)
    others = [t["team"] for t in result["teams"] if t["team"] != ask.team]
    with model_slots:
        text, source = reword(note, others)
    return {"lines": note["lines"], "text": text, "source": source}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    def page():
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
