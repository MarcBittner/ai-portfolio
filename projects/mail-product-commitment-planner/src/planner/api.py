from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

from .data import AI_CHECKS, PEOPLE, WEEKS, sample
from .engine import evaluate

app = FastAPI(title="mail-product-commitment-planner")
STATIC = Path(__file__).parent / "static"


class Team(BaseModel):
    id: str
    name: str
    engineers: int = Field(ge=1, le=200)
    unplanned: int = Field(ge=0, le=90)
    last_unplanned: int = Field(ge=0, le=100)


class Item(BaseModel):
    id: str
    team: str
    title: str
    kind: str
    effort: float = Field(gt=0, le=1000)
    due: int = Field(ge=1, le=WEEKS)
    owner: str
    support: str
    needs: list[str]
    checks: dict[str, bool] | None
    deferred: bool


class Plan(BaseModel):
    teams: list[Team] = Field(max_length=20)
    items: list[Item] = Field(max_length=100)

    @model_validator(mode="after")
    def references_exist(self):
        teams = {t.id for t in self.teams}
        ids = {i.id for i in self.items}
        if any(i.team not in teams or not set(i.needs) <= ids for i in self.items):
            raise ValueError("unknown team or dependency")
        return self


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return {"plan": sample(), "people": PEOPLE, "checks": AI_CHECKS}


@app.post("/api/evaluate")
def post_evaluate(plan: Plan):
    return evaluate(plan.model_dump())


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
