import math
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import bench, llm
from .agents import Claim, as_dict, decide
from .campaign import HERE, BadInput, Campaign, own, samples, with_objective
from .known import look

WEB = Path(__file__).resolve().parents[2] / "web" / "dist"
STARTS = 8
MAX_BODY = 400_000

app = FastAPI(title="Experiment planner replay", docs_url=None, redoc_url=None, openapi_url=None)

Name = Annotated[str, Field(max_length=60)]
Number = Annotated[float, Field(ge=-1e9, le=1e9, allow_inf_nan=False)]


class Which(BaseModel):
    campaign: Name
    csv: str = Field("", max_length=60_000)
    target: Number | None = None
    kept: Number | None = None

    def load(self) -> Campaign:
        if self.campaign == "own":
            if self.target is None:
                raise BadInput("Give the result that the campaign was after.")
            return own(self.csv, self.target, self.kept)
        if self.campaign not in samples():
            raise BadInput("There is no such campaign.")
        c = samples()[self.campaign]
        return c if self.target is None else with_objective(c, self.target, self.kept)


class Idea(BaseModel):
    factor: Name
    low: Number
    high: Number
    cites: list[Name] = Field(default=[], max_length=12)


class Step(Which):
    weeks: list[Annotated[list[Name], Field(max_length=200)]] = Field(max_length=200)
    dropped: list[Annotated[str, Field(max_length=120)]] = Field(default=[], max_length=200)
    idea: Idea | None = None
    guard: bool = True
    visitor: str = Field("", max_length=40, pattern=r"^[A-Za-z0-9-]*$")


class Measure(Step):
    picks: list[Annotated[list[Number], Field(max_length=6)]] = Field(min_length=1, max_length=200)


def _measured(c: Campaign, weeks: list[list[str]]) -> dict:
    n, out = 0, []
    for w, ids in enumerate(weeks, 1):
        for i in ids:
            n += 1
            r = c.by_id[i]
            out.append({"id": f"m{n:02d}", "team": i, "team_week": r.week, "week": w, "settings": r.settings, "result": r.result,
                        "kept": r.kept, "allowed": c.objective.allows(r), "reached": c.objective.reached(r)})
    return {"weeks": weeks, "runs": out, "line": bench.best_line(c, weeks), "reached": bench.reached(c, weeks),
            "left": len(c.runs) - n, "day": c.decision_day(len(weeks) + 1).isoformat()}


def _card(c: Campaign) -> dict:
    return {"id": c.id, "title": c.title, "factors": c.factors, "names": {f: c.names.get(f, f) for f in c.factors}, "ranges": c.ranges,
            "target": c.objective.target, "kept": c.objective.kept, "has_kept": c.has_kept, "runs": len(c.runs), "batch": c.batch,
            "result_name": c.result_name, "kept_name": c.kept_name}


def _chance(c: Campaign, first: list[str]) -> float | None:
    """Mean week of 200 random orders. None if the target is out of reach for any order."""
    if not any(c.objective.reached(r) for r in c.runs):
        return None
    found = [bench.reached(c, w) for w in bench.by_chance(c, first)]
    return round(sum(found) / len(found), 1)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    return {"campaigns": [_card(c) for c in samples().values()], "model": bool(llm.address()),
            "example": (HERE / "contact.csv").read_text(encoding="utf-8")}


@app.post("/api/open")
def open_campaign(q: Which):
    """Week 1 as the team ran it, and how the team, chance and the optimizer alone went on from there."""
    c = q.load()
    first = c.weeks[0]
    alone = bench.replay(c, first, agents=False)
    return {"card": _card(c), "now": _measured(c, [first]), "chance": _chance(c, first),
            "team": {"line": bench.best_line(c, c.weeks), "reached": bench.reached(c, c.weeks)},
            "optimizer": {"line": bench.best_line(c, alone), "reached": bench.reached(c, alone)}}


@app.post("/api/plan")
def plan(q: Step):
    c = q.load()
    known = look(c, q.weeks, q.guard)
    if not known.measured:
        raise BadInput("Open the campaign first.")
    if not known.candidates:
        raise BadInput("Every run of the campaign is measured. There is nothing left to plan.")
    idea = Claim(q.idea.factor, q.idea.low, q.idea.high, "Your claim.", q.idea.cites, "you") if q.idea else None
    claims, who = decide(known, set(q.dropped), idea, use_model=True, visitor=q.visitor)
    picks = bench.choose(known, c.batch, claims)
    for p in picks:
        p["claims"] = [n for n, x in enumerate(claims) if x.verdict == "keep" and x.low <= p["settings"][known.factors.index(x.factor)] <= x.high]
        if p["mean"] is not None:
            p.update(mean=round(p["mean"], 2), sd=round(p["sd"], 2), allowed=round(p["allowed"], 2))
    note = lambda n: {"id": n.id, "title": n.title, "published": n.published.isoformat(), "text": n.text}
    return {"week": known.week, "day": c.decision_day(known.week).isoformat(), "claims": [as_dict(x) for x in claims], "who": who, "picks": picks,
            "notes": [note(n) for n in known.notes], "withheld": [note(n) for n in known.withheld]}


@app.post("/api/measure")
def measure(q: Measure):
    c = q.load()
    look(c, q.weeks)
    try:
        ids = bench.names(c, q.weeks, [tuple(p) for p in q.picks])
    except IndexError:
        raise BadInput("One of these runs was never made by the team, so there is no result to look up.") from None
    return _measured(c, [*q.weeks, ids])


def _score(c: Campaign) -> dict:
    end = math.ceil(len(c.runs) / c.batch) + 1  # what a replay counts that never got there
    weeks = {"agents": [], "optimizer": []}
    for first in bench.starts(c, STARTS):
        for name, found in weeks.items():
            found.append(bench.reached(c, bench.replay(c, first, name == "agents")) or end)
    papers = [n for n in c.notes if n.published < c.decision_day(2)]
    return {"id": c.id, "title": c.title, "team": bench.reached(c, c.weeks), "chance": _chance(c, c.weeks[0]), "weeks": weeks,
            "papers": len(papers), "refuted": len(bench.refuted(c)),
            "leaked": bench.reached(c, bench.replay(c, c.weeks[0], True, guard=False)) if c.notes else None}


@lru_cache
def _sample_score(name: str) -> dict:
    return _score(samples()[name])


@app.post("/api/score")
def score(q: Which):
    """Both planners from the same eight first weeks. The agents work by rule here, so that the score can be repeated."""
    if q.campaign == "own":
        c = q.load()
        if not any(c.objective.reached(r) for r in c.runs):
            raise BadInput("No run of your campaign reaches the target, so there is nothing to score.")
        return _score(c)
    return _sample_score(Which(campaign=q.campaign).load().id)


@app.exception_handler(BadInput)
def bad_input(_: Request, e: BadInput):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
def bad_shape(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(p) for p in first["loc"][1:]) or "request"
    return JSONResponse({"error": f"The {where} cannot be used: {first['msg'].lower()}."}, 422)


@app.middleware("http")
async def limits(request: Request, call_next):
    api = request.url.path.startswith("/api/")
    if api and int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "This is more than the replay can take. Paste at most 200 runs."}, 413)
    answer = await call_next(request)
    if api:
        answer.headers["Cache-Control"] = "private, no-store"
    return answer


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
