"""Stateless service: each visitor's portfolio lives in their own browser."""

from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ideadesk import engine, seed

PAGE = Path(__file__).parent / "static" / "index.html"
app = FastAPI(title="idea-portfolio-desk")
Level = Field(ge=1, le=5)
Weight = Field(ge=0, le=10)


class Effort(BaseModel):
    curriculum: int = Field(ge=0, le=100)
    marketing: int = Field(ge=0, le=100)
    product: int = Field(ge=0, le=100)
    sales: int = Field(ge=0, le=100)


class Idea(BaseModel):
    title: str = Field(min_length=3, max_length=80)
    source: str = Field(default="", max_length=60)
    theme: str = Field(default="", max_length=40)
    summary: str = Field(default="", max_length=400)
    viability: int = Level
    measurability: int = Level
    impact: int = Level
    measure: str = Field(default="", max_length=200)
    effort: Effort


class Weights(BaseModel):
    viability: int = Weight
    measurability: int = Weight
    impact: int = Weight


class Milestone(BaseModel):
    name: str = Field(max_length=80)
    due: date


class Project(BaseModel):
    title: str = Field(max_length=80)
    owner: str = Field(max_length=60)
    measure: str = Field(max_length=200)
    effort: Effort
    launch: date
    override: str = Field(default="", max_length=300)
    milestones: list[Milestone] = Field(max_length=8)


class Task(BaseModel):
    task: str = Field(min_length=3, max_length=120)
    owner: str = Field(min_length=2, max_length=60)
    due: date
    done: bool = False


class Portfolio(BaseModel):
    ideas: list[Idea] = Field(max_length=40)
    weights: Weights
    projects: list[Project] = Field(default_factory=list, max_length=40)
    tasks: list[Task] = Field(default_factory=list, max_length=60)
    today: date


class Approval(Portfolio):
    title: str = Field(max_length=80)
    owner: str = Field(default="", max_length=60)
    launch: date
    override: str = Field(default="", max_length=300)


def refuse(call):
    try:
        return call()
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/seed")
def get_seed(today: date):
    return seed.state(today)


@app.post("/api/board")
def board(req: Portfolio):
    d = req.model_dump()
    out = refuse(lambda: engine.board(d["ideas"], d["weights"], d["projects"]))
    return {**out, "followups": engine.followups(d["tasks"], req.today)}


@app.post("/api/approve")
def approve(req: Approval):
    d = req.model_dump()
    return refuse(lambda: engine.approve(d["ideas"], d["weights"], d["projects"], req.title,
                                         req.owner, req.launch, req.today, req.override))


@app.post("/api/brief")
def brief(req: Portfolio):
    d = req.model_dump(mode="json")
    tasks = [t.model_dump() for t in req.tasks]
    return {"text": refuse(lambda: engine.brief(d["ideas"], d["weights"], d["projects"], tasks, req.today))}


@app.get("/")
def index():
    return FileResponse(PAGE)
