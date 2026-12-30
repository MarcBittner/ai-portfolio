from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import coach
from .data import TEAMS, TOOLS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="ai-coach-workflow-bench")
Step = Annotated[str, Field(max_length=200)]


class Work(BaseModel):
    steps: list[Step] = Field(min_length=1, max_length=20)


class Assistant(Work):
    tool: Literal["copilot", "chatgpt", "claude", "gemini"]
    goal: str = Field(min_length=1, max_length=200)


class Prompt(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {"teams": TEAMS, "tools": {k: v["name"] for k, v in TOOLS.items()}}


@app.post("/api/map")
def workflow_map(body: Work):
    return coach.map_workflow(body.steps)


@app.post("/api/setup")
def setup(body: Assistant):
    return coach.setup(body.tool, body.goal, body.steps)


@app.post("/api/check")
def check(body: Prompt):
    return coach.check_prompt(body.prompt)


@app.post("/api/session")
def session(body: Assistant):
    return coach.session_plan(body.tool, body.goal, body.steps)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
