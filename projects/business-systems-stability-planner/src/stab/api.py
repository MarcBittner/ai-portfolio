from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from stab import core

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Systems stability planner")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

Count = Annotated[int, Field(ge=0, le=10_000)]


class Figures(BaseModel):
    people: int = Field(ge=0, le=1_000_000)
    sev1: Count
    sev2: Count
    failed: Count
    restore: float = Field(ge=0, le=720)


class Scenario(BaseModel):
    budget: int = Field(core.DEFAULTS["budget"], ge=0, le=100_000_000)
    teams: int = Field(core.DEFAULTS["teams"], ge=1, le=12)
    hour_cost: float = Field(core.DEFAULTS["hour_cost"], ge=1, le=1000)
    systems: dict[str, Figures] = Field(default_factory=dict, max_length=len(core.SYSTEMS))
    work: list[str] = Field(default_factory=list, max_length=len(core.WORK))


class Shift(BaseModel):
    start: int = Field(ge=0, le=23)
    hours: int = Field(ge=0, le=24)


class Shifts(BaseModel):
    shifts: dict[str, Shift] = Field(min_length=1, max_length=len(core.SITES))


def known(field, values, allowed):
    bad = [v for v in values if v not in allowed]
    if bad:
        raise HTTPException(422, detail=[{"loc": ["body", field], "msg": f"unknown {field}: {bad[0][:40]}"}])


def systems_of(s: Scenario):
    known("systems", s.systems, core.SYSTEMS)
    known("work", s.work, core.WORK)
    return {
        k: (v[0], f.people, f.sev1, f.sev2, f.failed, f.restore) if (f := s.systems.get(k)) else v
        for k, v in core.SYSTEMS.items()
    }


def answer(s: Scenario, systems, chosen):
    p = core.plan(systems, chosen, s.budget, s.teams, s.hour_cost)
    p["note"] = core.note(p, s.budget, s.teams)
    return p


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/setup")
def setup():
    return {
        "defaults": core.DEFAULTS,
        "systems": [dict(zip(("id", "name", "people", "sev1", "sev2", "failed", "restore"), (k, *v), strict=True)) for k, v in core.SYSTEMS.items()],
        "work": [{"id": k, "label": v[0], "system": core.SYSTEMS[v[1]][0], "cost": v[2], "quarters": v[3], "needs": [core.WORK[n][0] for n in v[4]]} for k, v in core.WORK.items()],
        "sites": [{"id": k, "name": v[0], "start": v[1], "hours": v[2]} for k, v in core.SITES.items()],
    }


@app.post("/api/plan")
def plan(body: Scenario):
    systems = systems_of(body)
    return answer(body, systems, list(dict.fromkeys(body.work)))


@app.post("/api/best")
def best(body: Scenario):
    systems = systems_of(body)
    return answer(body, systems, core.best(systems, body.budget, body.teams))


@app.post("/api/cover")
def cover(body: Shifts):
    known("shifts", body.shifts, core.SITES)
    return core.cover({k: (v.start, v.hours) for k, v in body.shifts.items()})
