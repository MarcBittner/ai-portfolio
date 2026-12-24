"""Stateless: every request carries the exports it is about, and nothing a visitor sends is stored."""
from datetime import date
from functools import cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine, note
from .parse import HEADERS, DataError, load

SAMPLE = Path(__file__).parent / "sample"
SAMPLE_AS_OF = "2026-12-21"
WEB = Path(__file__).parents[2] / "web" / "dist"
MAX_FILE = 300_000
MAX_BODY = 2_000_000

app = FastAPI(title="Closed finding proof desk")


class PolicyIn(BaseModel):
    critical: int = Field(15, ge=1, le=730)
    high: int = Field(30, ge=1, le=730)
    medium: int = Field(90, ge=1, le=730)
    low: int = Field(180, ge=1, le=730)
    kev: int = Field(14, ge=1, le=730)
    exception_days: int = Field(90, ge=1, le=730)


class Exports(BaseModel):
    tickets: str = Field("", max_length=MAX_FILE)
    scans: str = Field("", max_length=MAX_FILE)
    assets: str = Field("", max_length=MAX_FILE)
    exceptions: str = Field("", max_length=MAX_FILE)
    retests: str = Field("", max_length=MAX_FILE)


class Question(BaseModel):
    files: Exports
    as_of: date = Field(ge=date(2000, 1, 1), le=date(2099, 12, 31))
    policy: PolicyIn = PolicyIn()
    scope: Literal["critical_kev", "all"] = "critical_kev"


class BodyLimit:
    """Counts the bytes as they arrive, so a request without a length is limited too."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.inner(scope, receive, send)
        chunks, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] != "http.request":
                return
            chunks.append(message.get("body", b""))
            size += len(chunks[-1])
            more = message.get("more_body", False)
            if size > MAX_BODY:
                response = JSONResponse({"problems": ["That is more than this demo accepts (2 MB)."]}, 413)
                return await response(scope, receive, send)
        body = [{"type": "http.request", "body": b"".join(chunks), "more_body": False}]

        async def replay():
            return body.pop() if body else await receive()

        await self.inner(scope, replay, send)


app.add_middleware(BodyLimit)


@app.exception_handler(DataError)
def data_error(_: Request, error: DataError) -> JSONResponse:
    return JSONResponse({"problems": error.problems}, 422)


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, error: RequestValidationError) -> JSONResponse:
    """Says which field is wrong without echoing what was sent."""
    return JSONResponse({"problems": [f"{'.'.join(str(x) for x in e['loc'][1:]) or 'request'}: {e['msg']}"
                                      for e in error.errors()[:8]]}, 422)


def answer(question: Question) -> dict:
    data = load(question.files.model_dump())
    return engine.evaluate(data, question.as_of, engine.Policy(**question.policy.model_dump()), question.scope)


@cache
def sample_files() -> dict:
    def text(name: str) -> str:
        return (SAMPLE / f"{name}.csv").read_text()

    return {"files": {name: text(name) for name in HEADERS},
            "rescan": {"scans": text("rescan_scans"), "retests": text("rescan_retests")}}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {**sample_files(), "as_of": SAMPLE_AS_OF, "policy": PolicyIn().model_dump()}


@app.post("/api/evaluate")
def evaluate(question: Question) -> dict:
    return answer(question)


@app.post("/api/note")
def monday_note(question: Question) -> dict:
    return note.write(answer(question))


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
