"""HTTP face. The three files and the terms arrive with each request; nothing is kept."""
import os
import threading
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import plan, question
from .files import FileError, load
from .sql import CONSTRUCTS

app = FastAPI(title="Warehouse switch-off planner")
SAMPLE = Path(__file__).parent / "sample"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class FilesIn(Strict):
    tables: str = Field(max_length=200_000)
    jobs: str = Field(max_length=700_000)
    log: str = Field(max_length=1_500_000)


class TermsIn(Strict):
    start: date = Field(ge=date(2020, 1, 1), le=date(2060, 1, 1))
    renewal: date = Field(ge=date(2020, 1, 1), le=date(2060, 1, 1))
    engineers: int = Field(ge=1, le=plan.MOST_ENGINEERS)
    day_rate: float = Field(ge=0, le=100_000)
    license: float = Field(ge=0, le=1e9)
    new_monthly: float = Field(ge=0, le=1e8)
    compare_weeks: int = Field(ge=0, le=26)
    testing: float = Field(ge=0, le=300)
    months: int = Field(0, ge=0, le=120)
    stopped: list[str] = Field(default_factory=list, max_length=500)
    owners: dict[str, Literal["keep", "agreed"]] = Field(default_factory=dict, max_length=2000)


class PlanIn(Strict):
    files: FilesIn
    terms: TermsIn


class QuestionIn(PlanIn):
    table: str = Field(max_length=300)


SAMPLE_TERMS = TermsIn(start=date(2027, 3, 1), renewal=date(2027, 6, 3), engineers=2, day_rate=1450, license=640_000,
                       new_monthly=18_000, compare_weeks=4, testing=50)


@app.exception_handler(FileError)
def file_error(_: Request, e: FileError):
    return JSONResponse({"problems": e.problems}, 422)


@app.exception_handler(RequestValidationError)
def field_error(_: Request, e: RequestValidationError):
    return JSONResponse({"problems": [
        f"{str(x['loc'][-1]).replace('_', ' ')}: {x['msg'][0].lower()}{x['msg'][1:]}" for x in e.errors()[:10]]}, 422)


@app.middleware("http")
async def no_store(request: Request, call_next):
    r = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        r.headers["Cache-Control"] = "no-store"
    return r


def _plan(body: PlanIn) -> plan.Plan:
    estate = load(body.files.tables, body.files.jobs, body.files.log)
    t = body.terms.model_dump()
    made = plan.build(estate, plan.Terms(**{**t, "stopped": tuple(t["stopped"])}))
    try:
        made.total, made.everything, made.waves  # noqa: B018
    except OverflowError:
        raise FileError(["The plan runs past the end of the calendar. Look at the sizes in the table list."]) from None
    return made


MAX_BODY = 4_000_000
MAX_HELD = 16_000_000  # request bytes of all visitors together
WAIT = 20  # seconds
_one = threading.Lock()


class Busy(Exception):
    pass


@app.exception_handler(Busy)
def busy(*_):
    return JSONResponse({"problems": [BUSY]}, 503, {"Retry-After": "5"})


BUSY = "Many people are planning at this moment. Please try again in a few seconds."


@contextmanager
def one_at_a_time():
    """A plan for the largest files takes much memory, so two are never worked out together."""
    if not _one.acquire(timeout=WAIT):
        raise Busy
    try:
        yield
    finally:
        _one.release()


class BodyLimit:
    """Stops reading a request once it is too large, so that one visitor cannot use up the memory of all."""

    def __init__(self, inner):
        self.inner = inner
        self.held = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            return await self.inner(scope, receive, send)
        mine = [0]
        try:
            await self.read(scope, receive, send, mine)
        finally:
            self.held -= mine[0]

    async def read(self, scope, receive, send, mine):
        def refuse(status, says):
            return JSONResponse({"problems": [says]}, status, {"Cache-Control": "no-store", "Connection": "close"})(scope, receive, send)

        parts, more = [], True
        while more:
            m = await receive()
            if m["type"] == "http.disconnect":
                return None
            parts.append(m.get("body", b""))
            mine[0] += len(parts[-1])
            self.held += len(parts[-1])
            more = m.get("more_body", False)
            if mine[0] > MAX_BODY:
                return await refuse(413, "This is too much to read. The three files may have about 2.4 MB together")
            if self.held > MAX_HELD:
                return await refuse(503, BUSY)
        whole = [{"type": "http.request", "body": b"".join(parts), "more_body": False}]

        async def replay():
            return whole.pop() if whole else await receive()
        return await self.inner(scope, replay, send)


app.add_middleware(BodyLimit)


@app.get("/health")
async def health():  # no worker thread, so it answers while plans wait for each other
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {"files": {k: (SAMPLE / f).read_text() for k, f in
                      {"tables": "tables.csv", "jobs": "jobs.sql", "log": "log.csv"}.items()}, "terms": SAMPLE_TERMS}


@app.post("/api/plan")
def make_plan(body: PlanIn):
    with one_at_a_time():
        return JSONResponse(jsonable_encoder(_answer(_plan(body), body)))


def _answer(p: plan.Plan, body: PlanIn) -> dict:
    e = p.e
    direct: dict[str, dict] = {t: {} for t in e.tables}
    for x in e.log:
        for t in x.sql.reads & set(e.tables):
            d = direct[t].setdefault((x.who, x.kind), {"who": x.who, "kind": x.kind, "runs": 0, "months": set()})
            d["runs"] += x.runs
            d["months"].add(x.month)
    everyone = {}
    for x in e.log:
        if x.kind == "reader":
            r = everyone.setdefault(x.who, {"who": x.who, "runs": 0, "last": x.month})
            r["runs"] += x.runs
            r["last"] = max(r["last"], x.month)
    return {
        "total": p.total, "everything": p.everything, "engineers_needed": p.engineers_needed, "both_sides": p.both_sides,
        "exact": len(p.needs) <= plan.EXACT_UP_TO, "waiting": p.waiting, "lost": p.lost, "log_short": p.log_short,
        "window": p.window, "log_months": e.months, "empty_months": p.empty_months,
        "blind": p.blind, "blind_jobs": p.blind_jobs, "unlisted": e.unlisted, "kept_name": plan.KEPT,
        "readers": [{**r, "stopped": r["who"] in body.terms.stopped, "in_window": r["who"] in p.readers,
                     "tables": len(set(p.needs.get(r["who"], ())) & set(e.tables))} for _, r in sorted(everyone.items())],
        "tables": [{"name": t.name, "size_gb": t.size_gb, "area": t.area, "days": p.item_days(t.name), "fate": p.fate[t.name],
                    "makers": sorted(p.graph.makers.get(t.name, [])),
                    "feeds": sorted(j.name for j in e.jobs.values() if t.name in j.sql.reads),
                    "log": [{**d, "months": sorted(d["months"])} for d in direct[t.name].values()]} for t in e.tables.values()],
        "jobs": [{"name": j.name, "schedule": j.schedule, "view": bool(j.view), "text": j.text, "moving": j.name in p.jobs_moving,
                  "days": p.item_days(f"job:{j.name}"), "constructs": sorted(j.sql.constructs)} for j in e.jobs.values()],
        "waves": p.waves, "rates": plan.DAYS, "constructs": CONSTRUCTS, "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/question")
def ask_owner(body: QuestionIn):
    with one_at_a_time():
        p = _plan(body)
    if body.table not in p.fate:
        return JSONResponse({"problems": [f"{body.table} is not in the table list"]}, 422)
    if p.fate[body.table].move:
        return JSONResponse({"problems": [f"{body.table} moves, so there is nothing to ask"]}, 409)
    return question.write(p, body.table)


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web/dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True))
