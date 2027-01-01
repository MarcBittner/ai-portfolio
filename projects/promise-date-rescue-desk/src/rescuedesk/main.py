import os
import threading
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.exceptions import HTTPException

from . import advice, importer, sample
from .model import Plan

MAX_BODY = 300_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))

app = FastAPI(title="Promise date rescue desk")
# A forecast is pure arithmetic in Python threads: two at once take longer than one after the other.
turn = threading.Lock()
LONGEST_WAIT = 20  # seconds


class Move(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["first", "owner", "reviewer", "support", "workaround", "cut", "date", "slip", "arrived", "away", "grow"]
    promise: str | None = None
    item: str | None = None
    handover: str | None = None
    person: str | None = None
    to: str | None = None
    monday: date | None = None
    due: date | None = None
    days: int | None = Field(None, ge=1, le=60)


class ReviewIn(BaseModel):
    plan: Plan
    promise: str | None = None


class ApplyIn(BaseModel):
    plan: Plan
    moves: list[Move] = Field(min_length=1, max_length=4)


class ImportIn(BaseModel):
    plan: Plan
    text: str
    today: date


# The page's own names for the fields, so that an error names the place where the visitor can put it right.
LABELS = {
    "items": "Work, in order", "promises": "Promised dates", "handovers": "Handovers from other teams",
    "people": "The squad", "away": "days away", "support": "Support weeks", "history": "Finished work",
    "past_handovers": "Past handovers", "today": "Today", "hold_at": "A date holds from (%)",
    "review_days": "Review takes (days)", "support_share": "Support duty takes (% of a day)",
    "learning_factor": "A new area takes (times as long)", "title": "work", "due": "date", "start": "from", "end": "to",
    "to": "promised to", "knows": "areas", "after": "waits for", "cut": "part that can wait", "what": "text",
    "actual": "took", "days_late": "days late", "monday": "week from Monday",
}


def _problem(e: dict) -> str:
    kind, ctx, last = e["type"], e.get("ctx", {}), e["loc"][-1] if e["loc"] else ""

    def limit(key):
        return f"{ctx[key] * (100 if last == 'support_share' else 1):g}"

    def rows(n):
        return f"{n} row{'' if n == 1 else 's'}"
    if kind == "value_error":
        return e["msg"].removeprefix("Value error, ")
    if kind == "missing":
        return "is missing."
    if kind == "greater_than":
        return f"must be above {limit('gt')}."
    if kind == "greater_than_equal":
        return f"must be at least {limit('ge')}."
    if kind == "less_than_equal":
        return f"must be at most {limit('le')}."
    if kind == "string_too_short":
        return "is empty."
    if kind == "string_too_long":
        return f"is longer than {ctx['max_length']} characters."
    if kind == "too_short":
        return f"needs at least {rows(ctx['min_length'])}."
    if kind == "too_long":
        return f"has more than {rows(ctx['max_length'])}."
    return "needs a date." if kind.startswith("date") else "is not in the expected form."


def _sentence(errors) -> str:
    parts = []
    for e in errors[:4]:
        loc = [x for x in e["loc"] if x not in ("body", "plan")]
        if not loc and e["loc"][-1:] == ("plan",) and e["type"] not in ("value_error", "missing"):
            return "This is not a plan saved from this page."
        names = [f"row {x + 1}" if isinstance(x, int) else "days left" if x == "days" and loc[0] == "items" and len(loc) == 3
                 else LABELS.get(x, x) for x in loc]
        where = ", ".join(names) or ("plan" if e["type"] != "value_error" else "")
        problem = _problem(e)
        parts.append(where + (" " if problem == "is missing." else ": ") + problem if where else problem)
    return " | ".join(parts)[:800]


@app.exception_handler(HTTPException)
async def no_such_page(request: Request, e: HTTPException):
    path = request.url.path
    if e.status_code == 404 and request.method == "GET" and path != "/" and not path.startswith("/api"):
        return RedirectResponse("/")
    return JSONResponse({"error": "There is nothing at this address."}, e.status_code)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    return JSONResponse({"error": _sentence(e.errors())}, 422)


@app.exception_handler(ValidationError)
async def invalid_plan(_: Request, e: ValidationError):
    return JSONResponse({"error": _sentence(e.errors())}, 422)


@app.exception_handler(advice.NotPossible)
@app.exception_handler(importer.Unreadable)
async def refused(_: Request, e: ValueError):
    return JSONResponse({"error": str(e)[:800]}, 422)


@app.exception_handler(Exception)
async def unexpected(_: Request, e: Exception):
    return JSONResponse({"error": "The server could not work this out. Your plan is unchanged."}, 500)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"error": "This plan is too large."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return sample.load().model_dump(mode="json")


@app.get("/api/import/example")
def example():
    return {"text": importer.EXAMPLE}


@app.post("/api/review")
def review(body: ReviewIn):
    if not turn.acquire(timeout=LONGEST_WAIT):
        return JSONResponse({"error": "Many forecasts are running right now. Press the button again in a moment."}, 429)
    try:
        # The plan goes back with every optional list filled in: the page reads all of them.
        return {**advice.review(body.plan, body.promise), "plan": body.plan}
    finally:
        turn.release()


@app.post("/api/apply")
def apply(body: ApplyIn):
    return {"plan": advice.apply(body.plan, [m.model_dump(mode="json", exclude_none=True) for m in body.moves])}


@app.post("/api/import")
def import_list(body: ImportIn):
    plan, report = importer.read(body.text, body.plan, body.today)
    return {"plan": plan, "report": report}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
