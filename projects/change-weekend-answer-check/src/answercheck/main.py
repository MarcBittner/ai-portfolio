import os
import time
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai
from .grade import correction, grade
from .model import MAX_YAML, Scenario, fmt, from_yaml, plain_error, to_yaml
from .reading import read
from .rules import RULES, Slot
from .samples import SAMPLES
from .solver import analyse, stop_at
from .writing import brief_text, sheet, solution_text

app = FastAPI(title="Change weekend answer check")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
BUDGET = 6.0


class Quote(BaseModel):
    change: str = Field(max_length=20)
    quote: str = Field(max_length=2000)


class Case(BaseModel):
    scenario: Scenario
    answer: str = Field(default="", max_length=12_000)
    disputes: dict[str, Annotated[str, Field(max_length=300)]] = Field(default={}, max_length=60)
    quotes: list[Quote] = Field(default=[], max_length=10)

    def reading(self):
        return ai.with_quotes(self.scenario, self.answer, read(self.scenario, self.answer),
                              [q.model_dump() for q in self.quotes])


class Brief(BaseModel):
    scenario: Scenario


class Text(BaseModel):
    yaml: str = Field(max_length=MAX_YAML)


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    size = request.headers.get("content-length", "")
    if request.method == "POST" and not size.isdigit():
        return JSONResponse({"detail": "The request does not say how long it is"}, 411)
    if request.method == "POST" and int(size) > 120_000:
        return JSONResponse({"detail": "That is too much text for this demo"}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def explain(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    path = tuple(p for p in first["loc"] if p not in ("body", "scenario"))
    return JSONResponse({"detail": plain_error(first, path)}, 422)


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip()


def bounded() -> None:
    stop_at.set(time.monotonic() + BUDGET)


def graded(case: Case) -> dict:
    return grade(case.scenario, case.answer, case.disputes, case.reading())


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": "configured" if os.environ.get("LLM_GATEWAY_URL") else "none"}


@app.get("/api/samples")
def samples() -> dict:
    return {"samples": SAMPLES, "rules": RULES}


@app.post("/api/check")
def check_answer(case: Case) -> dict:
    bounded()
    g = graded(case)
    g.pop("_plan_fixed")
    return g | {"unread": ai.unread(case.scenario, case.reading()), "times": clock(case.scenario)}


def clock(sc: Scenario) -> dict:
    """The fixed times of the brief in minutes, for the timeline."""
    return {"windows": [[sc.t(w.opens), sc.t(w.closes)] for w in sc.windows],
            "freezes": [{"system": f.system, "from": sc.t(f.starts), "to": sc.t(f.ends),
                         "changes": [c.id for c in sc.changes if f.system in c.takes_down]} for f in sc.freezes],
            "due": {c.id: sc.t(c.due) for c in sc.changes if c.due},
            "backup": {c.id: sc.t(c.backup_ready) for c in sc.changes if c.backup_ready}}


@app.post("/api/correct")
def correct_answer(case: Case) -> dict:
    bounded()
    sc = case.scenario
    fixed, given = correction(sc, case.answer, case.reading())
    if fixed.plan is None:
        raise HTTPException(409, "No valid plan was found for this brief, so there is nothing to correct towards. "
                                 "Open Test the brief to see why.")

    def words(s: Slot | None) -> str:
        return f"{fmt(sc, s.start)}, {s.owner or 'no owner'}" if s else "left out"

    edits = [{"change": i, "title": sc.by_id[i].title, "from": words(given.get(i)), "to": words(fixed.plan.get(i))}
             for i in fixed.edited]
    stated = [f"{f['change'] or 'Whole plan'}: {f['text']}" for f in graded(case)["findings"] if f["kind"] == "fact"]
    return {"text": solution_text(sc, fixed.plan), "edits": edits, "stated": stated, "proven": fixed.proven}


@app.post("/api/test-brief")
def test_brief(brief: Brief) -> dict:
    bounded()
    return analyse(brief.scenario)


@app.post("/api/new-answer")
def new_answer(brief: Brief, request: Request) -> dict:
    bounded()
    return ai.answer(brief.scenario, visitor(request))


@app.post("/api/read-rest")
def read_rest(case: Case, request: Request) -> dict:
    return ai.find_missing(case.scenario, case.answer, case.reading(), visitor(request))


@app.post("/api/sheet")
def evaluation_sheet(case: Case) -> dict:
    bounded()
    g = graded(case)
    plan = g["_plan_fixed"]() if g["verdict"] in ("Reject", "Revise") else None
    return {"markdown": sheet(case.scenario, g, case.answer, solution_text(case.scenario, plan) if plan else None)}


@app.post("/api/brief/from-yaml")
def brief_from_yaml(text: Text) -> dict:
    try:
        return {"scenario": from_yaml(text.yaml).model_dump()}
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/brief/text")
def brief_as_text(brief: Brief) -> dict:
    return {"yaml": to_yaml(brief.scenario), "text": brief_text(brief.scenario)}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
