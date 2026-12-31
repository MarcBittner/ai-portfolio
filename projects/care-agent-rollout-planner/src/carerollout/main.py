import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from . import data, engine

app = FastAPI(title="Care agent rollout planner")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


class System(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=60)
    how: str = Field(max_length=40)
    api: bool
    phi: bool
    baa: bool


class Process(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=80)
    team: str = Field(min_length=1, max_length=40)
    cases: int = Field(ge=0, le=1_000_000)
    minutes: float = Field(gt=0, le=600)
    share: float = Field(ge=0, le=1)
    review_minutes: float = Field(ge=0, le=600)
    systems: list[str] = Field(min_length=1, max_length=10)
    writes: bool


class PlanRequest(BaseModel):
    processes: list[Process] = Field(max_length=40)
    systems: list[System] = Field(max_length=20)
    rate: float = Field(ge=0, le=1000)
    fee: float = Field(ge=0, le=10_000_000)

    @model_validator(mode="after")
    def known_systems(self):
        ids = {s.id for s in self.systems}
        for p in self.processes:
            if set(p.systems) - ids:
                raise ValueError(f"{p.name}: unknown system")
        return self


class Case(BaseModel):
    case: str = Field(min_length=1, max_length=20)
    agent: str = Field(min_length=1, max_length=40)
    record: str = Field(min_length=1, max_length=40)


class CheckRequest(BaseModel):
    sample: list[Case] = Field(min_length=1, max_length=200)
    target: float = Field(ge=50, le=100)
    hours: float = Field(ge=0, le=1_000_000)


@app.exception_handler(RequestValidationError)
async def readable(_: Request, e: RequestValidationError):
    problems = []
    for x in e.errors()[:8]:
        where = " > ".join(str(p) for p in x["loc"] if p != "body")
        text = x["msg"].removeprefix("Value error, ")
        problems.append(f"{where}: {text}" if where else text)
    return JSONResponse({"detail": problems}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {"org": data.ORG, "systems": data.SYSTEMS, "processes": data.PROCESSES,
            "sample": [{"case": c, "agent": a, "record": r} for c, a, r in data.SAMPLE]}


@app.post("/api/plan")
def make_plan(r: PlanRequest) -> dict:
    d = r.model_dump()
    return engine.plan(d["processes"], d["systems"], r.rate, r.fee)


@app.post("/api/check")
def make_check(r: CheckRequest) -> dict:
    return engine.check([c.model_dump() for c in r.sample], r.target, r.hours)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
