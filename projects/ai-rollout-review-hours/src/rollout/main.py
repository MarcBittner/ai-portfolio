import os
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import note, sample
from .hours import Loan, LoanError
from .intake import FIRST_DAY, LAST_DAY, Change, DataError, Reviewer, parse_changes, parse_reviewers
from .rules import Rules, review, suggest_loans

MAX_BODY = 2_000_000
app = FastAPI(title="AI coding rollout and review hours")
SAMPLE = (parse_changes(sample.changes_csv()), parse_reviewers(sample.REVIEWERS))
Name = Annotated[str, Field(min_length=1, max_length=60)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class RulesIn(Strict):
    margin: float = Field(5, ge=1, le=20)
    min_changes: int = Field(30, ge=10, le=500)
    pace: int = Field(400, ge=50, le=2000)
    skim_limit: float = Field(20, ge=0, le=100)
    growth: float = Field(25, ge=0, le=200)


class LoanIn(Strict):
    reviewer: Name
    team: Name
    area: Name
    hours: float = Field(gt=0, le=40)


class ReviewIn(Strict):
    """Everything the answer depends on. The server keeps nothing between requests."""
    changes_csv: str | None = None
    reviewers_csv: str | None = None
    as_of: date | None = Field(None, ge=FIRST_DAY, le=LAST_DAY + timedelta(days=1))
    scopes: dict[Name, Annotated[int, Field(ge=0, le=3)]] = {}
    rules: RulesIn = RulesIn()
    loans: list[LoanIn] = Field([], max_length=500)


class DecisionIn(Strict):
    action: Literal["widen", "hold", "narrow"] | None = None
    reason: str = Field("", max_length=400)


class NoteIn(ReviewIn):
    decisions: dict[Name, DecisionIn] = {}


def refuse(status: int, *problems: str) -> JSONResponse:
    return JSONResponse({"problems": [p.encode("utf-8", "replace").decode() for p in problems]}, status_code=status)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdecimal():
            return refuse(411, "The request must state its length")
        if int(length) > MAX_BODY:
            return refuse(413, "The files are over the limit of 2 MB")
    return await call_next(request)


@app.exception_handler(DataError)
async def bad_data(_: Request, e: DataError):
    return refuse(422, *e.problems)


@app.exception_handler(LoanError)
@app.exception_handler(note.DecisionError)
async def bad_plan(_: Request, e: ValueError):
    return refuse(422, str(e))


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, e: RequestValidationError):
    return refuse(422, *(f"{' '.join(str(p) for p in x['loc'][1:])}: {x['msg']}" for x in e.errors()[:5]))


def load(q: ReviewIn) -> tuple[list[Change], list[Reviewer], dict[str, int], Rules, date]:
    rules = Rules(**q.rules.model_dump())
    if (q.changes_csv is None) != (q.reviewers_csv is None):
        raise DataError(["Both files are needed: changes and reviewers"])
    if q.changes_csv is None:
        return *SAMPLE, {**sample.SCOPES, **q.scopes}, rules, sample.AS_OF
    rows, people = parse_changes(q.changes_csv), parse_reviewers(q.reviewers_csv)
    as_of = q.as_of or max(r.merged for r in rows) + timedelta(days=1)
    if not any(r.merged < as_of for r in rows):
        raise DataError([f"No change was merged before {as_of}"])
    return rows, people, q.scopes, rules, as_of


def loans(q: ReviewIn) -> list[Loan]:
    return [Loan(**x.model_dump()) for x in q.loans]


@app.get("/health")
def health():
    return {"status": "ok", "model": "gateway" if os.environ.get("LLM_GATEWAY_URL") else "none"}


@app.get("/api/sample")
def sample_files():
    return {"changes_csv": sample.changes_csv(), "reviewers_csv": sample.REVIEWERS}


@app.post("/api/review")
def do_review(q: ReviewIn):
    rows, people, scopes, rules, as_of = load(q)
    return review(rows, people, scopes, rules, loans(q), as_of)


@app.post("/api/loans/suggest")
def do_suggest(q: ReviewIn):
    rows, people, scopes, rules, as_of = load(q)
    found = suggest_loans(rows, people, scopes, rules, as_of)
    return review(rows, people, scopes, rules, found, as_of)


@app.post("/api/note")
def do_note(q: NoteIn):
    rows, people, scopes, rules, as_of = load(q)
    result = review(rows, people, scopes, rules, loans(q), as_of)
    return note.write(note.facts(result, {t: d.model_dump() for t, d in q.decisions.items()}))


web = Path(os.environ.get("WEB_DIST") or Path(__file__).resolve().parents[2] / "web" / "dist")
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True))
