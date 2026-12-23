from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import review
from .tasks import TASKS

WEB = Path(__file__).resolve().parents[2] / "web"
app = FastAPI(title="sre-task-proving-ground")

Grader = Literal["draft", "hardened"]


class Attempt(BaseModel):
    grader: Grader = "hardened"
    files: dict[str, str] = Field(max_length=4)


class Verdict(BaseModel):
    verdict: Literal["accept", "send back"]
    ticked: list[str] = Field(default=[], max_length=10)
    comment: str = Field(default="", max_length=2000)


def known(table: dict, key: str):
    if key not in table:
        raise HTTPException(404, "not found")
    return table[key]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/tasks")
def tasks():
    return [
        {"id": k, "title": t["title"], "prompt": t["prompt"], "files": t["files"], "candidates": t["candidates"]}
        for k, t in TASKS.items()
    ]


@app.post("/api/tasks/{task_id}/prove")
def prove(task_id: str, grader: Grader = "hardened"):
    known(TASKS, task_id)
    return review.prove(task_id, grader)


@app.post("/api/tasks/{task_id}/check")
def check(task_id: str, attempt: Attempt):
    known(TASKS, task_id)
    return review.run(task_id, attempt.grader, attempt.files)


@app.get("/api/reviews")
def reviews():
    return {"judgement": review.JUDGEMENT, "submissions": [review.checklist(k) for k in review.SUBMISSIONS]}


@app.post("/api/reviews/{sub_id}")
def decide(sub_id: str, body: Verdict):
    known(review.SUBMISSIONS, sub_id)
    refused = review.decide(sub_id, body.verdict, body.ticked, body.comment)
    if refused:
        raise HTTPException(409, refused)
    return {"id": sub_id, "verdict": body.verdict}
