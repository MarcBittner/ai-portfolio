"""Serves the page and the check. Nothing is kept between two requests: the browser holds the plans and the book."""

from __future__ import annotations

from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import check, sample
from .book import MAX_BOOK, read_book
from .plan import MAX_XML, InputError, changes, edit, raw, read_plan, title

STATIC = Path(__file__).parent / "static"
MAX_BODY = 200_000
# One check at a time: they would share one processor anyway, and several large ones together run out of memory.
CHECKING = Lock()

app = FastAPI(title="Billing plan change check", docs_url=None, redoc_url=None)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Rules(Strict):
    pay_days: Annotated[int, Field(ge=1, le=60)] = 15
    notice_days: Annotated[int, Field(ge=1, le=60)] = 10
    jump: Annotated[float, Field(ge=1.1, le=20)] = 2.0


class Check(Strict):
    current: Annotated[str, Field(max_length=MAX_XML + 1)]
    proposed: Annotated[str, Field(max_length=MAX_XML + 1)]
    book: Annotated[str, Field(max_length=MAX_BOOK + 1)]
    rules: Rules = Rules()


class One(Check):
    account: Annotated[str, Field(max_length=30)]


class Edit(Strict):
    current: Annotated[str, Field(max_length=MAX_XML + 1)]
    proposed: Annotated[str, Field(max_length=MAX_XML + 1)]
    take_out: Annotated[list[str], Field(max_length=20)] = []
    use: Annotated[dict[str, str], Field(max_length=20)] = {}


@app.middleware("http")
async def limits(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY or "transfer-encoding" in request.headers):
        response = JSONResponse({"error": f"The input is too long. The limit is {MAX_BODY // 1000} KB in all."}, 413)
    else:
        response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api") else "no-cache"
    return response


@app.exception_handler(InputError)
async def wrong_input(_: Request, e: InputError):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def wrong_request(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    limits = {
        "pay_days": "Days to pay: enter a whole number from 1 to 60.",
        "notice_days": "Days of notice: enter a whole number from 1 to 60.",
        "jump": "Largest jump: enter a number from 1.1 to 20.",
        "current": f"Plan in use: enter XML of at most {MAX_XML:,} characters.",
        "proposed": f"New plan: enter XML of at most {MAX_XML:,} characters.",
        "book": f"Policies: enter a list of at most {MAX_BOOK:,} characters.",
    }
    text = next((limits[p] for p in reversed(first["loc"]) if p in limits), "The request cannot be read.")
    return JSONResponse({"error": text}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return {"current": sample.CURRENT, "proposed": sample.PROPOSED, "book": sample.BOOK, "rules": Rules().model_dump()}


@app.post("/api/check")
def post_check(c: Check):
    current, proposed = read_plan(c.current, "Plan in use"), read_plan(c.proposed, "New plan")
    book = read_book(c.book)
    with CHECKING:
        result = check.review(current, proposed, book, check.HouseRules(**c.rules.model_dump()))
    return result | {"title": title(c.proposed), "current_title": title(c.current), "rule_names": check.RULES}


@app.post("/api/account")
def post_account(c: One):
    account = next((a for a in read_book(c.book) if a.number == c.account), None)
    if account is None:
        raise InputError("This policy is not in the list any more. Press Check again.")
    return check.compare(account, read_plan(c.current, "Plan in use"), read_plan(c.proposed, "New plan"))


@app.post("/api/edit")
def post_edit(e: Edit):
    changed = changes(read_plan(e.current, "Plan in use"), read_plan(e.proposed, "New plan"))
    back = {p: raw(e.current, p) for p in e.take_out if p in changed}
    return {"proposed": edit(e.proposed, back | e.use)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/", StaticFiles(directory=STATIC), name="static")
