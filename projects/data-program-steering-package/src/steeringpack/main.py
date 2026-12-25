"""Serves the page and works out packages. Nothing a visitor sends is kept on disk."""
from pathlib import Path
from typing import Literal

import yaml
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from .board import board, plans
from .model import Program
from .package import pass_week
from .schedule import Unplannable

HERE = Path(__file__).parent
SAMPLE_TEXT = (HERE / "sample.yaml").read_text()
SAMPLE = Program(**yaml.safe_load(SAMPLE_TEXT))
MAX_BODY = 200_000


class NoAlias(yaml.SafeLoader):
    """Aliases are allowed, but only few, so a small file cannot unfold into a huge one."""

    def __init__(self, stream):
        super().__init__(stream)
        self.aliases = 0

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            self.aliases += 1
            if self.aliases > 20:
                raise yaml.YAMLError("more than 20 aliases")
        return super().compose_node(parent, index)


class Ask(BaseModel):
    program: Program
    picks: dict[str, str] | None = None
    prefer: Literal["margin", "client"] = "margin"


class Text(BaseModel):
    text: str = Field(max_length=100_000)


app = FastAPI(title="Data program steering package")


@app.middleware("http")
async def guard(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


class SizeLimit:
    """Counts what arrives, because a request need not say how long it is."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            return await self.app(scope, receive, send)
        body, more = b"", True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > MAX_BODY:
                said = {"detail": "This is more than 200 KB. A program of 40 items needs about 10 KB."}
                return await JSONResponse(said, 413)(scope, receive, send)
        messages = [{"type": "http.request", "body": body, "more_body": False}]

        async def again():
            return messages.pop() if messages else await receive()

        return await self.app(scope, again, send)


app.add_middleware(SizeLimit)


def problem(e: ValidationError | RequestValidationError) -> str:
    first = e.errors()[0]
    where = " > ".join(str(x) for x in first["loc"] if x not in ("body", "program"))
    said = first["msg"].removeprefix("Value error, ")
    more = len(e.errors()) - 1
    return (f"{where}: " if where else "") + said + (f" ({more} more)" if more else "")


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    return JSONResponse({"detail": problem(e)}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {"program": SAMPLE.model_dump(mode="json"), "text": SAMPLE_TEXT}


@app.post("/api/board")
def make_board(ask: Ask) -> dict:
    events = ask.program.events
    if ask.picks is not None and (set(ask.picks) != set(events) or any(o not in events[e].options for e, o in ask.picks.items())):
        raise HTTPException(422, "The answers do not fit the events of this program.")
    try:
        return board(ask.program, ask.picks, ask.prefer)
    except Unplannable as e:
        raise HTTPException(422, f"This program cannot be planned: {e}") from None


@app.post("/api/week")
def week(program: Program) -> dict:
    try:
        plans(program)
        return pass_week(program).model_dump(mode="json")
    except Unplannable as e:
        raise HTTPException(422, f"This program cannot be planned: {e}") from None


@app.post("/api/read")
def read(body: Text) -> dict:
    """Reads a program written as YAML."""
    try:
        raw = yaml.load(body.text, Loader=NoAlias)
    except (yaml.YAMLError, RecursionError, ValueError) as e:
        mark = getattr(e, "problem_mark", None)
        what = getattr(e, "problem", None) or str(e)
        raise HTTPException(422, f"This is not valid YAML{f', line {mark.line + 1}' if mark else ''}: {what}") from None
    if not isinstance(raw, dict):
        raise HTTPException(422, "The text must hold a program with contract, roles, items, milestones and events.")
    try:
        program = Program(**{str(k): v for k, v in raw.items()})
        plans(program)
        return program.model_dump(mode="json")
    except ValidationError as e:
        raise HTTPException(422, problem(e)) from None
    except Unplannable as e:
        raise HTTPException(422, f"This program cannot be planned: {e}") from None


plans(SAMPLE)
app.mount("/", StaticFiles(directory=HERE / "web", html=True), name="web")
