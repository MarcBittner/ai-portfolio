from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="Security post and budget planner")
PAGE = Path(__file__).parent / "static" / "index.html"


class Post(BaseModel):
    id: str = Field(max_length=40)
    name: str = Field(max_length=60)
    role: Literal["officer", "lead", "supervisor"]
    hours: float = Field(ge=0, le=24)
    days: float = Field(ge=0, le=7)
    people: int = Field(ge=0, le=20)
    by: Literal["inhouse", "contract"]


class Settings(BaseModel):
    wage_officer: float = Field(core.SETTINGS["wage_officer"], ge=0, le=500)
    wage_lead: float = Field(core.SETTINGS["wage_lead"], ge=0, le=500)
    wage_supervisor: float = Field(core.SETTINGS["wage_supervisor"], ge=0, le=500)
    benefits_pct: float = Field(core.SETTINGS["benefits_pct"], ge=0, le=200)
    contract_rate: float = Field(core.SETTINGS["contract_rate"], ge=0, le=500)
    overtime_tax_pct: float = Field(core.SETTINGS["overtime_tax_pct"], ge=0, le=100)
    leave_hours: int = Field(core.SETTINGS["leave_hours"], ge=0, le=600)
    sick_hours: int = Field(core.SETTINGS["sick_hours"], ge=0, le=400)
    training_hours: int = Field(core.SETTINGS["training_hours"], ge=0, le=400)
    have_officer: float = Field(core.SETTINGS["have_officer"], ge=0, le=2000)
    have_lead: float = Field(core.SETTINGS["have_lead"], ge=0, le=500)
    have_supervisor: float = Field(core.SETTINGS["have_supervisor"], ge=0, le=500)
    budget: float = Field(core.SETTINGS["budget"], ge=0, le=1e9)


class Plan(BaseModel):
    posts: list[Post] = Field(max_length=60)
    settings: Settings = Settings()


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {"posts": core.as_posts(core.CURRENT), "new_site": core.as_posts(core.NEW_SITE), "settings": core.SETTINGS}


@app.post("/api/plan")
def plan(body: Plan):
    posts, settings = [p.model_dump() for p in body.posts], body.settings.model_dump()
    return {**core.plan(posts, settings), "request": core.request_text(posts, settings)}
