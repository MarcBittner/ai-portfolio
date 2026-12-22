from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from taskbench import engine, sandbox
from taskbench.catalog import TASKS

WEB = Path(__file__).parent / "web"
app = FastAPI(title="Coding task verifier bench")
Level = Literal["examples", "hardened"]


def task_or_404(key: str):
    if key not in TASKS:
        raise HTTPException(404, "no such task")
    return TASKS[key]


class AuditRequest(BaseModel):
    level: Level = "hardened"
    pinned: bool = False


class Submission(AuditRequest):
    source: str = Field(max_length=sandbox.MAX_SOURCE)


@app.get("/health")
def health():
    return {"status": "ok", "tasks": len(TASKS)}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/tasks")
def tasks():
    return [
        {
            "key": t.key,
            "kind": t.kind,
            "title": t.title,
            "statement": t.statement,
            "pin": t.pin,
            "target": t.target,
            "environment": engine.environment(t),
        }
        for t in TASKS.values()
    ]


@app.post("/api/tasks/{key}/audit")
def audit(key: str, req: AuditRequest):
    task_or_404(key)
    return engine.audit(key, req.level, req.pinned)


@app.post("/api/tasks/{key}/verify")
def verify(key: str, req: Submission):
    result = engine.run_once(task_or_404(key), req.source, req.level, req.pinned)
    result.pop("seen")
    return result
