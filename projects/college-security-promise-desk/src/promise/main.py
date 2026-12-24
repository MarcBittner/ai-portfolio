"""The API keeps nothing: every request carries the tables and the reader's choices."""
import os
import threading
from collections.abc import Callable
from contextlib import contextmanager
from datetime import UTC, date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.requests import Request as HttpRequest

from .answer import Request, answer
from .choose import Choices, Plan, choose
from .errors import InputError
from .explain import calls, can_move, listed, money, shortage, unmanaged
from .note import as_csv, note
from .sample import monday, sample
from .tables import FIXED, RISKS, Book, parse_book

MAX_BODY = 300_000
WAIT_SECONDS = 25.0
OUTSIDE_LIMIT = 1_000_000
EXTRA_HOURS = 5
SOLVERS = threading.BoundedSemaphore(1)  # One large plan at a time is what a small machine can hold in memory.
DIST = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
RISK_NAMES = {n: name for name, n in RISKS.items()}

app = FastAPI(title="College security promise desk", version="0.1.0")


class Tables(BaseModel):
    starts_on: str = Field(max_length=20)
    people: str
    colleges: str
    work: str

    def book(self) -> Book:
        return parse_book(self.starts_on, self.people, self.colleges, self.work)


class PlanRequest(BaseModel):
    tables: Tables
    choices: Choices = Choices()


class OptionRequest(PlanRequest):
    kind: Literal["team", "outside", "extra"]


class AskRequest(PlanRequest):
    request: Request


class Busy(Exception):
    pass


@contextmanager
def solver():
    if not SOLVERS.acquire(timeout=WAIT_SECONDS):
        raise Busy
    try:
        yield
    finally:
        SOLVERS.release()


def refuse(status: int, *problems: str) -> JSONResponse:
    return JSONResponse({"problems": list(problems)}, status)


@app.middleware("http")
async def limit_body(request: HttpRequest, call_next: Callable):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return refuse(411, "Send a Content-Length header.")
        if int(length) > MAX_BODY:
            return refuse(413, f"The three tables together may be {MAX_BODY // 1000} KB.")
    return await call_next(request)


@app.exception_handler(InputError)
async def input_error(_: HttpRequest, e: InputError):
    return refuse(422, *e.problems)


@app.exception_handler(Busy)
async def busy(_: HttpRequest, __: Busy):
    return refuse(429, "Other visitors are planning right now. Try again in a moment.")


@app.exception_handler(RequestValidationError)
async def request_error(_: HttpRequest, e: RequestValidationError):
    return refuse(422, *(f"{' '.join(str(p) for p in x['loc'][2:]) or 'request'}: {x['msg']}" for x in e.errors()[:8]))


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return sample(monday(datetime.now(UTC).date()))


def count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def headline(book: Book, plan: Plan, to_call: list[dict]) -> str:
    items = {i.id: i for i in book.work}
    missed = [items[r.id] for r in plan.rows if r.status in ("late", "nobody") and items[r.id].set_by != "us"]
    asked = {items[r.id].college for r in plan.rows if r.status == "moved" and items[r.id].set_by != "us"}
    if missed:
        names = listed(sorted({i.college for i in missed}))
        return f"{count(len(missed), 'promise breaks', 'promises break')}: {names}."
    paid = {i.college for i in book.work if i.set_by == "contract"}
    pay = [c for c in to_call if c["kind"] == "money" and c["college"] in paid]
    ifs = [f"{count(len(asked), 'college accepts', 'colleges accept')} a new date"] * bool(asked)
    payers = ("approves", "approve") if asked else ("college approves", "colleges approve")
    ifs += [f"{count(len(pay), *payers)} more hours"] * bool(pay)
    return f"Every promise holds{' if ' * bool(ifs)}{' and '.join(ifs)}."


def alone_line(book: Book, alone: dict) -> str:
    if not alone["missed"]:
        return "If nobody changes anything, every date holds."
    fixed = f", {alone['fixed']} of them incident or legal work" if alone["fixed"] else ""
    n, of = len(alone["missed"]), len(book.work)
    return f"If nobody decides, {n} of {of} dates {'breaks' if n == 1 else 'break'}{fixed}."


@app.post("/api/plan")
def make_plan(body: PlanRequest):
    # Every visitor starts from the same sample, so its plan is worked out once and is there at once for the next.
    if body.choices == Choices() and body.tables.model_dump() == sample(monday(datetime.now(UTC).date())):
        return first_plan(body.tables.starts_on)
    return work_out(body.tables.book(), body.choices)


@lru_cache(maxsize=2)
def first_plan(starts_on: str) -> dict:
    return work_out(parse_book(**sample(date.fromisoformat(starts_on))), Choices())


def work_out(book: Book, choices: Choices) -> dict:
    with solver():
        plan = choose(book, choices)
    short, alone, to_call = shortage(book, choices), unmanaged(book, choices), calls(book, plan, choices)
    carried = []
    for c in book.colleges.values():
        gap = money(book, plan, c) if choices.funding.get(c.name) == "no" else None
        if gap:
            carried.append({"college": c.name, "hours": gap["hours"], "cost": gap["cost"]})
    top, sub = headline(book, plan, to_call), alone_line(book, alone)
    work = [{"id": i.id, "college": i.college, "work": i.work, "needs": i.needs, "hours": i.hours, "due": i.due,
             "set_by": i.set_by, "risk": RISK_NAMES[i.risk], "owner": i.owner, "status": r.status, "person": r.person,
             "by": r.by, "finish": r.finish, "handover": r.handover, "needs_access": r.needs_access,
             "can_move": can_move(book, i, choices.dates.get(i.id)),
             "movable": i.set_by not in FIXED and i.move_to is not None, "in_notice": i.can_move(book),
             "able": [p.name for p in book.people if i.needs in p.skills and p.name not in i.not_by]}
            for i, r in zip(book.work, plan.rows, strict=True)]
    people = [{"name": p.name, "role": p.role, "outside": p.outside,
               "weeks": [round(h, 1) for h in plan.weeks[p.name]], "room": [round(h, 1) for h in plan.room[p.name]],
               "alone": alone["people"].get(p.name)} for p in book.people if not p.outside or sum(plan.weeks[p.name])]
    return {"headline": top, "alone": sub, "alone_missed": alone["missed"], "alone_handover": alone["handover"], "shortage": short, "calls": to_call,
            "people": people, "work": work, "carried": carried, "spend": plan.spend, "extra": round(plan.extra, 1),
            "proven": plan.proven, "warnings": book.warnings, "colleges": list(book.colleges),
            "skills": sorted({s for p in book.people for s in p.skills}),
            "week_starts": [book.calendar.day(n * 5) for n in range(4)], "last_day": book.calendar.last,
            "note": note(book, plan, top, sub, short, to_call, carried), "file": as_csv(book, plan)}


@app.post("/api/option")
def option(body: OptionRequest):
    """The same dates and answers with other means: the team alone, bought help, or longer weeks."""
    book = body.tables.book()
    means = {"team": {"budget": 0, "extra_hours": 0}, "outside": {"budget": OUTSIDE_LIMIT, "extra_hours": 0},
             "extra": {"budget": 0, "extra_hours": EXTRA_HOURS}}[body.kind]
    choices = body.choices.model_copy(update=means)
    with solver():
        plan = choose(book, choices)
    if body.kind == "outside":
        choices = choices.model_copy(update={"budget": plan.spend})
    own = {i.id for i in book.work if i.set_by == "us"}
    return {"kind": body.kind, "missed": sum(r.status in ("late", "nobody") for r in plan.rows if r.id not in own),
            "moved": sum(r.status == "moved" for r in plan.rows if r.id not in own),
            "handover": round(sum(r.handover for r in plan.rows), 1), "extra": round(plan.extra, 1),
            "spend": plan.spend, "choices": {"budget": choices.budget, "extra_hours": choices.extra_hours}}


@app.post("/api/ask")
def ask(body: AskRequest):
    book = body.tables.book()
    with solver():
        return answer(book, body.choices, body.request)


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))
