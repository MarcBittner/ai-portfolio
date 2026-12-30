from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .content import BY_ID, SETUPS, TASKS
from .grading import experiment, grade

app = FastAPI(title="Did the agent do the work?", docs_url=None, redoc_url=None)
INDEX = Path(__file__).parent / "static" / "index.html"


class Run(BaseModel):
    task: str = Field(max_length=40)
    actions: list[str] = Field(max_length=20)
    message: str = Field(max_length=1000)


class Experiment(BaseModel):
    candidate: str = Field("reread", pattern="^(reread|short)$")
    trials: int = Field(20, ge=2, le=200)


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/tasks")
def tasks():
    out = []
    for t in TASKS:
        actions = [{"id": k, "label": v[0], "wrong": k in t["traps"]} for k, v in (t["steps"] | t["traps"]).items()]
        out.append({k: t[k] for k in ("id", "title", "ask", "memory", "claim")} | {"actions": actions})
    setups = [{"id": k, "label": v["label"]} for k, v in SETUPS.items() if k != "current"]
    return {"tasks": out, "setups": setups}


@app.post("/api/grade")
def grade_run(body: Run):
    task = BY_ID.get(body.task)
    if not task:
        raise HTTPException(422, "task: no such task.")
    if any(a not in task["steps"] and a not in task["traps"] for a in body.actions):
        raise HTTPException(422, "actions: this task has no such action.")
    if not body.message.strip():
        raise HTTPException(422, "message: write what the agent reported.")
    return grade(body.task, body.actions, body.message)


@app.post("/api/experiment")
def run_experiment(body: Experiment):
    return experiment(body.candidate, body.trials)
