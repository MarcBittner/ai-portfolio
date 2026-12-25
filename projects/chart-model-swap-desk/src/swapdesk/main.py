import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from starlette.exceptions import HTTPException

from . import marks
from .models import Desk, Question, Settings, Short, Strict
from .review import fill, review
from .sample import sample
from .table import EXAMPLE, BadTable, from_table

MAX_BODY = 3_000_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
LABELS = {
    "limit": "Harmful misses you accept", "volume": "Answers a month", "current_price": "Price of the current model",
    "candidate_price": "Price of the candidate", "current_seconds": "Seconds of the current model",
    "candidate_seconds": "Seconds of the candidate", "minutes": "Minutes for a needless answer", "sureness": "How sure",
}
BOUNDS = {"greater_than_equal": ("ge", "must be at least"), "less_than_equal": ("le", "must be at most")}

app = FastAPI(title="Chart Model Swap Desk", docs_url=None, redoc_url=None, openapi_url=None)


class MarkRequest(Strict):
    text: Annotated[str, Field(max_length=6000)]
    ask: Annotated[str, Field(max_length=300)] = ""
    rule: Annotated[str, Field(max_length=800)] = ""
    words: Annotated[list[Short], Field(max_length=40)] = []


class FillRequest(Strict):
    question: Question
    settings: Settings


class TableRequest(Strict):
    table: str
    settings: Settings = Settings()


def refuse(text: str, status: int = 422) -> JSONResponse:
    return JSONResponse({"error": text}, status)


def explain(err: dict) -> str:
    where, kind, ctx = err["loc"], err["type"], err.get("ctx") or {}
    if kind == "value_error":
        text = str(ctx.get("error", err["msg"]))
        return text[0].upper() + text[1:] + "."
    if kind == "json_invalid" or len(where) < 2:
        return "The request could not be read."
    label = LABELS.get(str(where[-1]), str(where[-1]))
    if kind in BOUNDS:
        key, text = BOUNDS[kind]
        return f"{label} {text} {ctx[key]:,g}."
    return f"{label} is not valid."


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    return refuse(explain(exc.errors()[0]))


@app.exception_handler(BadTable)
async def bad_table(_: Request, exc: BadTable):
    text = str(exc)
    return refuse(text[0].upper() + text[1:])


@app.exception_handler(HTTPException)
async def nothing_here(request: Request, exc: HTTPException):
    path = request.url.path
    if exc.status_code == 404 and request.method == "GET" and path != "/" and not path.startswith(("/api/", "/assets/")):
        return RedirectResponse("/")
    return refuse("There is nothing at this address." if exc.status_code == 404 else "The request could not be read.", exc.status_code)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return refuse("The request has no length.", 411)
        if int(size) > MAX_BODY:
            return refuse("That is too much text for one request. The most is 3 MB.", 413)
    response = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return sample()


@app.get("/api/example")
def get_example():
    return {"table": EXAMPLE}


@app.post("/api/review")
def post_review(desk: Desk):
    return review(desk)


@app.post("/api/fill")
def post_fill(q: FillRequest):
    return fill(q.question, q.settings)


@app.post("/api/mark")
def post_mark(q: MarkRequest):
    return marks.mark(q.text, q.ask, q.rule, q.words, marks.gateway())


@app.post("/api/from-table")
def post_table(q: TableRequest):
    return from_table(q.table, q.settings)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
