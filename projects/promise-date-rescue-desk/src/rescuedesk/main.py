import os
import threading
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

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


def _sentence(errors) -> str:
    parts = []
    for e in errors[:4]:
        where = " ".join(str(x + 1 if isinstance(x, int) else x) for x in e["loc"] if x not in ("body", "plan"))
        text = e["msg"].removeprefix("Value error, ")
        parts.append(f"{where}: {text}" if where else text if "." in text or "|" in text else f"plan: {text}")
    return " | ".join(parts)[:800]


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
        return advice.review(body.plan, body.promise)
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
