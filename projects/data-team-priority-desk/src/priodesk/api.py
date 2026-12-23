from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import brief, plan, requests, warehouse

app = FastAPI(title="data-team-priority-desk")


class NewRequest(BaseModel):
    team: str = Field(pattern="^(Sales|Customer Success|Product|Marketing|Growth)$")
    title: str = Field(min_length=3, max_length=120)
    decision: str = Field(min_length=3, max_length=120)
    due_days: int = Field(ge=1, le=180)
    value_usd: int = Field(ge=0, le=5_000_000)
    effort_days: int = Field(ge=1, le=30)
    skill: str = Field(pattern="^(analyst|engineer|senior engineer)$")
    shape: str = Field(pattern="^(watch|repeat|text|question)$")
    learner_level: bool = False


class PlanIn(BaseModel):
    pinned: list[str] = Field(default=[], max_length=20)
    added: list[NewRequest] = Field(default=[], max_length=10)


@app.get("/health")
def health():
    return {"status": "ok", "data_checks": warehouse.checks()}


@app.post("/api/plan")
def make_plan(body: PlanIn):
    extra = [{"id": f"N-{i:02d}", **r.model_dump()} for i, r in enumerate(body.added, 1)]
    return plan.plan(requests.seed() + extra, body.pinned)


@app.get("/api/risks")
def get_risks():
    return {"accounts": warehouse.risks()}


@app.get("/api/definitions")
def get_definitions():
    return {**warehouse.definitions(), "checks": warehouse.checks()}


@app.post("/api/brief")
def make_brief(request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return brief.write(warehouse.risks(), visitor)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
