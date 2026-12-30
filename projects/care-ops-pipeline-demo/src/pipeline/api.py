from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import core
from .samples import SAMPLES

app = FastAPI(title="Care operations improvement pipeline")
STATIC = Path(__file__).parent / "static"


class Step(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    minutes: float = Field(gt=0, le=480)
    kind: Literal["retype", "draft", "search", "wait", "judgement"]


class Pilot(BaseModel):
    before: list[float] = Field(default=[], max_length=100)
    after: list[float] = Field(default=[], max_length=100)
    invited: int = Field(default=0, ge=0, le=10000)
    weekly_users: int = Field(default=0, ge=0, le=10000)
    errors_before: int = Field(default=0, ge=0, le=10000)
    errors_after: int = Field(default=0, ge=0, le=10000)


class Item(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=80)
    department: str = Field(min_length=1, max_length=60)
    data: Literal["public", "business", "staff", "resident_health", "credentials"]
    stage: Literal["Discover", "Diagnose", "Prioritize", "Design", "Pilot", "Validate", "Scale"] = "Discover"
    runs_per_week: int = Field(gt=0, le=10000)
    build_days: int = Field(gt=0, le=365)
    steps: list[Step] = Field(min_length=1, max_length=20)
    observed_with: str = Field(default="", max_length=80)
    root_cause: str = Field(default="", max_length=400)
    owner: str = Field(default="", max_length=80)
    training_plan: str = Field(default="", max_length=400)
    privacy_signoff: bool = False
    target_percent: int = Field(default=30, gt=0, le=95)
    pilot: Pilot = Pilot()


class Portfolio(BaseModel):
    items: list[Item] = Field(max_length=50)


def _data(item: Item):
    d = item.model_dump()
    if any(t <= 0 for t in d["pilot"]["before"] + d["pilot"]["after"]):
        raise HTTPException(422, [{"loc": ["body", "pilot"], "msg": "Timings must be above zero"}])
    if d["pilot"]["weekly_users"] > d["pilot"]["invited"]:
        raise HTTPException(422, [{"loc": ["body", "pilot", "weekly_users"],
                                   "msg": "Cannot be more than the number invited"}])
    return d


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    return {"stages": core.STAGES, "shares": core.SHARES, "hourly_cost": core.HOURLY_COST, "items": SAMPLES}


@app.post("/api/rank")
def rank(body: Portfolio):
    return core.rank([_data(i) for i in body.items])


@app.post("/api/advance")
def advance(item: Item):
    d = _data(item)
    need = core.missing(d)
    if need:
        raise HTTPException(409, need)
    return {"stage": core.STAGES[core.STAGES.index(d["stage"]) + 1]}


@app.post("/api/playbook", response_class=PlainTextResponse)
def playbook(item: Item):
    return core.playbook(_data(item))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
