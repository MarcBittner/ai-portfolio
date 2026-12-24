import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .claims import check
from .desk import CannotDecide, Pilot, Settings, decide, fair_test
from .log import MAX_PILOTS, BadLog, Case, parse

app = FastAPI(title="AI pilot verdict desk")
SAMPLE = Path(__file__).parent / "sample"
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 3_000_000


class Log(BaseModel):
    log: str = Field(max_length=MAX_BODY)


class Book(BaseModel):
    """Everything a visitor can change. It travels with each request, so the server keeps nothing."""
    log: str | None = Field(default=None, max_length=MAX_BODY)
    pilots: list[Pilot] = Field(min_length=1, max_length=MAX_PILOTS)
    settings: Settings = Settings()


class Claims(BaseModel):
    book: Book
    pilot: str
    text: str = Field(min_length=5, max_length=4_000)


class FairTest(BaseModel):
    book: Book
    pilot: str
    cases_per_kind: int = Field(ge=4, le=40, multiple_of=4)


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"errors": ["That is more than 3 MB. Send fewer rows or fewer columns."]}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    out = []
    for x in e.errors():
        field = next((str(p) for p in reversed(x["loc"]) if isinstance(p, str)), "request").replace("_", " ")
        out.append(f"Check {field}: {x['msg'][0].lower()}{x['msg'][1:]}.")
    return JSONResponse({"errors": out[:8]}, 422)


@app.exception_handler(BadLog)
@app.exception_handler(CannotDecide)
def refused(_: Request, e: ValueError) -> JSONResponse:
    return JSONResponse({"errors": [str(e)]}, 422)


@app.exception_handler(HTTPException)
def failed(_: Request, e: HTTPException) -> JSONResponse:
    return JSONResponse({"errors": [e.detail]}, e.status_code)


@lru_cache(maxsize=1)
def sample_rows() -> tuple[Case, ...]:
    return tuple(parse((SAMPLE / "log.csv").read_text())[0])


def rows_of(book: Book) -> list[Case]:
    return list(sample_rows()) if book.log is None else parse(book.log)[0]


def only(rows: list[Case], pilot: str) -> list[Case]:
    if found := [c for c in rows if c.pilot == pilot]:
        return found
    raise HTTPException(404, "There is no such pilot in the log.")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return json.loads((SAMPLE / "pilots.json").read_text()) | {"settings": Settings().model_dump()}


@app.get("/api/sample/log.csv")
def sample_log() -> FileResponse:
    return FileResponse(SAMPLE / "log.csv", media_type="text/csv", filename="sample-case-log.csv")


@app.post("/api/log/read")
def read_log(body: Log) -> dict:
    rows, bad = parse(body.log)
    return {"rows": len(rows), "skipped": bad,
            "pilots": [Pilot(name=n).model_dump() for n in dict.fromkeys(c.pilot for c in rows)]}


@app.post("/api/decide")
def make_decisions(book: Book) -> dict:
    return decide(rows_of(book), book.pilots, book.settings)


@app.post("/api/claims")
def check_claims(body: Claims, request: Request) -> dict:
    rows = only(rows_of(body.book), body.pilot)
    chosen = [p for p in body.book.pilots if p.name == body.pilot]
    result = decide(rows, chosen, body.book.settings)["pilots"][0]
    who = request.headers.get("x-forwarded-for", "").split(",")[0] or (request.client.host if request.client else "")
    return check(body.text, result, hashlib.sha256(who.encode()).hexdigest()[:16])


@app.post("/api/fair-test")
def make_fair_test(body: FairTest) -> dict:
    return {"sheet": fair_test(only(rows_of(body.book), body.pilot), body.cases_per_kind)}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
