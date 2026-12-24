"""HTTP layer. Nothing is stored: the browser sends the log, the server answers and forgets it."""
import json
import re
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints, field_validator

from .backfill import script
from .parse import BadLog, parse_events
from .records import Rule
from .review import Partner, Plan, review

HERE = Path(__file__).parent
MAX_BODY = 600_000
MAX_PARTNERS = 60
NO_STORE = {"Cache-Control": "private, no-store"}

app = FastAPI(title="Device identity rule rollout", docs_url=None, redoc_url=None)


class RuleIn(BaseModel):
    follow_repairs: bool = True
    label_is_housing: bool = True
    hold_bad_digit: bool = True


class PartnerIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    notice_days: int = Field(10, ge=0, le=90)
    told_on: date | None = None
    ask_before_withdrawal: bool = False
    agreed: bool = False


class Ask(BaseModel):
    events: str = Field(max_length=MAX_BODY)
    partners: list[PartnerIn] = Field(max_length=MAX_PARTNERS)
    rule: RuleIn = RuleIn()
    today: date
    release: date
    hours: float = Field(ge=0, le=1000, allow_inf_nan=False)
    undo: bool = False

    @field_validator("today", "release")
    @classmethod
    def sane(cls, v: date) -> date:
        if not 2000 <= v.year <= 2100:
            raise ValueError("needs a year from 2000 to 2100")
        return v


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"errors": ["The request has no length."]}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"errors": ["The log is too long. Paste at most 500 KB."]}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = NO_STORE["Cache-Control"] if request.url.path.startswith("/api") else "no-cache"
    return response


@app.exception_handler(BadLog)
async def bad_log(_, exc: BadLog):
    return JSONResponse({"errors": exc.errors}, 422)


@app.exception_handler(RequestValidationError)
async def bad_request(_, exc: RequestValidationError):
    def line(e):
        where = " ".join(str(p) for p in e["loc"][1:])
        return re.sub(r"^\s*:?\s*", "", f"{where}: {e['msg'].removeprefix('Value error, ')}.")
    return JSONResponse({"errors": [line(e) for e in exc.errors()[:8]]}, 422)


def run(ask: Ask) -> dict:
    names = [p.name for p in ask.partners]
    if len(set(names)) != len(names):
        raise BadLog(["A partner is listed twice."])
    if ask.release < ask.today:
        raise BadLog(["The release day is before today."])
    late = [p.name for p in ask.partners if p.told_on and p.told_on > ask.today]
    if late:
        raise BadLog([f"{late[0]}: the day they were told is after today."])
    partners = [Partner(**p.model_dump()) for p in ask.partners]
    events = parse_events(ask.events)
    count = len({e.partner for e in events})
    if count > MAX_PARTNERS:
        raise BadLog([f"The log names {count} partners. This page takes at most {MAX_PARTNERS}."])
    return review(events, Plan(Rule(**ask.rule.model_dump()), partners, ask.today, ask.release, ask.hours))


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {
        "events": (HERE / "sample/events.csv").read_text(),
        "partners": json.loads((HERE / "sample/partners.json").read_text()),
        "rule": Rule().__dict__, "today": "2027-01-11", "release": "2027-01-19", "hours": 6,
    }


@app.post("/api/review")
def post_review(ask: Ask):
    return run(ask)


@app.post("/api/backfill")
def post_backfill(ask: Ask):
    text = script(run(ask), ask.undo)
    if not text:
        return JSONResponse({"errors": ["No partner may switch yet, so there is nothing to backfill."]}, 409)
    return PlainTextResponse(text)


@app.get("/")
def index():
    return FileResponse(HERE / "web/index.html")


app.mount("/", StaticFiles(directory=HERE / "web"))
