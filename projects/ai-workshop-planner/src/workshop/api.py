from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import core, data

app = FastAPI(title="AI workshop planner")
STATIC = Path(__file__).parent / "static"


class UseCase(BaseModel):
    id: str = Field(max_length=60)
    team: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=100)
    need: str = Field(min_length=1, max_length=300)
    people: int = Field(ge=1, le=1000)
    per_week: int = Field(ge=1, le=1000)
    minutes: int = Field(ge=1, le=480)
    effort: Literal["low", "medium", "high"]
    sensitivity: Literal["public", "internal", "confidential", "personal"]
    output: str = Field(default="a short draft", max_length=100)


class RankRequest(BaseModel):
    use_cases: list[UseCase] = Field(max_length=50)


class KitRequest(BaseModel):
    use_case: UseCase
    audience: Literal["executive", "manager", "team", "enduser"]
    tool: Literal["copilot", "chatgpt", "claude"]


class PromptRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class Team(BaseModel):
    team: str = Field(max_length=40)
    seats: int = Field(ge=1, le=10000)
    week1: int = Field(ge=0, le=10000)
    week4: int = Field(ge=0, le=10000)
    confidence: float = Field(ge=1, le=5)
    hours_saved: float = Field(ge=0, le=10000)
    wrong_answers: int = Field(ge=0, le=10000)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"client": data.CLIENT, "use_cases": core.rank(data.USE_CASES), "audiences": {k: v["label"] for k, v in data.AUDIENCES.items()}, "tools": data.TOOLS, "sensitivity": data.SENSITIVITY, "teams": [core.follow_up(t) for t in data.TEAMS], "sample_prompt": data.SAMPLE_PROMPT, "share_saved": core.SHARE_SAVED}


@app.post("/api/rank")
def rank(req: RankRequest):
    return core.rank([u.model_dump() for u in req.use_cases])


@app.post("/api/kit")
def kit(req: KitRequest):
    return core.build_kit(req.use_case.model_dump(), req.audience, req.tool)


@app.post("/api/check-prompt")
def check(req: PromptRequest):
    return core.check_prompt(req.text)


@app.post("/api/follow-up")
def follow(team: Team):
    return core.follow_up(team.model_dump())


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
