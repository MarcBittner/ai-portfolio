import os
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import bundle, desk, note

MAX_BODY = 1_500_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
app = FastAPI(title="Staff app production intake", docs_url="/api/docs", openapi_url="/api/openapi.json")

Id = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,60}$")]
Line = Annotated[str, StringConstraints(max_length=200, strip_whitespace=True)]
Name = Annotated[str, StringConstraints(min_length=1, max_length=80, strip_whitespace=True)]
Files = Annotated[dict[str, str], Field(max_length=bundle.MAX_FILES)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Form(Strict):
    id: Id
    name: Name
    builder: Line = "Unknown"
    department: Line = ""
    purpose: Line = ""
    people: int = Field(1, ge=1, le=1_000_000)
    audience: Literal["builder", "team", "company", "customers"] = "team"
    data: Literal["none", "internal", "personal", "regulated"] = "internal"
    action: Literal["reads", "drafts", "writes"] = "reads"
    hours: float = Field(0, ge=0, le=60)
    measured: bool = False
    revenue: float = Field(0, ge=0, le=1e10)
    run_cost: float = Field(0, ge=0, le=1e8)
    live: bool = False
    backup: Line = ""
    covered_by: Line = ""


class Changes(Strict):
    people: int | None = Field(None, ge=1, le=1_000_000)
    audience: Literal["builder", "team", "company", "customers"] | None = None
    data: Literal["none", "internal", "personal", "regulated"] | None = None
    action: Literal["reads", "drafts", "writes"] | None = None
    hours: float | None = Field(None, ge=0, le=60)
    measured: bool | None = None
    revenue: float | None = Field(None, ge=0, le=1e10)
    run_cost: float | None = Field(None, ge=0, le=1e8)
    live: bool | None = None
    backup: Line | None = None
    covered_by: Line | None = None


class Limits(Strict):
    engineer: int = Field(ge=0, le=100_000)
    security: int = Field(ge=0, le=100_000)
    support: int = Field(ge=0, le=100_000)


class Rates(Strict):
    staff: float = Field(ge=0, le=10_000)
    engineer: float = Field(ge=0, le=10_000)
    unmeasured: float = Field(ge=0, le=100)


class Acceptance(Strict):
    app: Id
    control: Annotated[str, StringConstraints(max_length=10)]
    approver: Annotated[str, StringConstraints(max_length=20)]
    until: date
    instead: Annotated[str, StringConstraints(max_length=400)]


class Accepted(Acceptance):
    covers: list[Annotated[str, StringConstraints(max_length=1000)]] = Field(max_length=2000)


class Source(Strict):
    version: Literal["v1", "v2", "v3"] | None = None
    files: Files | None = None


class Added(Strict):
    form: Form
    files: Files


class State(Strict):
    today: date
    limits: Limits
    rates: Rates
    approved_hosts: list[Annotated[str, StringConstraints(max_length=253)]] = Field(max_length=30)
    acceptances: list[Accepted] = Field(max_length=100)
    pins: list[Id] = Field(max_length=20)
    forms: dict[Id, Changes] = Field(max_length=20)
    sources: dict[Id, Source] = Field(max_length=20)
    added: list[Added] = Field(max_length=4)

    def plain(self) -> dict:
        s = self.model_dump()
        s["forms"] = {k: {f: v for f, v in x.items() if v is not None} for k, x in s["forms"].items()}
        ids = [a["form"]["id"] for a in s["added"]]
        if len(set(ids)) < len(ids) or set(ids) & {a["id"] for a in desk.REGISTER["apps"]}:
            raise HTTPException(422, "Two apps have the same id")
        try:
            for x in [*s["added"], *s["sources"].values()]:
                if x["files"]:
                    x["files"] = bundle.check(x["files"])
        except bundle.BadBundle as e:
            raise HTTPException(422, str(e)) from None
        return s


class OneApp(Strict):
    state: State
    app: Id


class AskAccept(Strict):
    state: State
    asked: Acceptance


class Pasted(Strict):
    text: str = Field(max_length=bundle.MAX_BYTES * 2)


class BodyLimit:
    """Counts the bytes that arrive, because a chunked request does not announce its size."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        body, more = b"", True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > MAX_BODY:
                return await JSONResponse({"detail": "This is too large. The limit is 200 KB of source"}, 413)(scope, receive, send)
        waiting = [{"type": "http.request", "body": body, "more_body": False}]

        async def replay():
            return waiting.pop() if waiting else await receive()

        return await self.app(scope, replay, send)


app.add_middleware(BodyLimit)


@app.exception_handler(RequestValidationError)
async def plain_message(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    field = next((str(x) for x in reversed(first["loc"]) if isinstance(x, str) and x != "body"), "request")
    return JSONResponse({"detail": f"{field}: {first['msg']}"}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/start")
def start() -> dict:
    return {"state": desk.start_state(), "rules": desk.rules(), "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/board")
def board(state: State) -> dict:
    return desk.board(state.plain())


@app.post("/api/app")
def one_app(ask: OneApp) -> dict:
    found = desk.detail(ask.state.plain(), ask.app)
    if not found:
        raise HTTPException(404, "There is no such app")
    return found


@app.post("/api/accept")
def accept(ask: AskAccept) -> dict:
    try:
        return desk.accept(ask.state.plain(), ask.asked.model_dump())
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/read-text")
def read_text(pasted: Pasted) -> dict:
    try:
        return {"files": bundle.from_text(pasted.text)}
    except bundle.BadBundle as e:
        raise HTTPException(422, str(e)) from None


@app.post("/api/read-file")
def read_file(file: UploadFile) -> dict:
    try:
        return {"files": bundle.from_upload(file.filename or "app.py", file.file.read())}
    except bundle.BadBundle as e:
        raise HTTPException(422, str(e)) from None


@app.post("/api/note")
def builder_note(ask: OneApp) -> dict:
    found = desk.detail(ask.state.plain(), ask.app)
    if not found:
        raise HTTPException(404, "There is no such app")
    if not note.facts(found):
        raise HTTPException(409, "Nothing is open, so there is nothing to ask the builder")
    return note.write(found)


@app.post("/api/record")
def record(state: State) -> PlainTextResponse:
    return PlainTextResponse(desk.record(state.plain()), media_type="text/markdown; charset=utf-8")


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
