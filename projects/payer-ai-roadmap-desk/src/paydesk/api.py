from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="Payer AI roadmap desk")
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Idea(BaseModel):
    id: str = Field(max_length=40)
    area: str = Field(max_length=60)
    name: str = Field(min_length=1, max_length=120)
    volume: int = Field(ge=0, le=1_000_000)
    minutes: float = Field(gt=0, le=600)
    share: float = Field(ge=0, le=100)
    data: int = Field(ge=1, le=5)
    points: int = Field(ge=1, le=100)
    run_cost: float = Field(ge=0, le=100)
    pattern: str = Field(pattern="^(rules|rag|copilot|agent)$")
    coverage: bool = False
    member: bool = False


class Settings(BaseModel):
    hourly_cost: float = Field(48, ge=1, le=500)
    point_cost: float = Field(9000, ge=0, le=100_000)
    points_per_wave: int = Field(21, ge=1, le=200)
    waves: int = Field(3, ge=1, le=6)


class Request(BaseModel):
    ideas: list[Idea] = Field(min_length=1, max_length=40)
    settings: Settings = Settings()


class Pilot(BaseModel):
    coverage: bool = False
    cases: int = Field(ge=1, le=1_000_000)
    correct: int = Field(ge=0)
    overridden: int = Field(ge=0)
    minutes_before: float = Field(gt=0, le=600)
    minutes_after: float = Field(ge=0, le=600)
    unsafe: int = Field(ge=0)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start():
    return {"ideas": core.IDEAS, "areas": core.AREAS, "patterns": core.PATTERNS, "settings": core.DEFAULTS}


@app.post("/api/plan")
def plan(req: Request):
    if len({i.id for i in req.ideas}) != len(req.ideas):
        raise HTTPException(422, "two ideas share an id")
    result = core.plan([i.model_dump() for i in req.ideas], req.settings.model_dump())
    return {**result, "readout": core.readout(result)}


@app.post("/api/pilot")
def pilot(p: Pilot):
    if max(p.correct, p.overridden, p.unsafe) > p.cases:
        raise HTTPException(422, "a count is larger than the cases reviewed")
    return core.pilot(**p.model_dump())
