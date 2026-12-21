from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import domain, engine

STATIC = Path(__file__).parent / "static"
app = FastAPI(title=domain.TITLE)


class Run(BaseModel):
    scenario: str = "clean"
    question: str = Field(default="", max_length=400)


class Ask(BaseModel):
    question: str = Field(default="", max_length=400)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta() -> dict:
    return {
        "title": domain.TITLE,
        "tagline": domain.TAGLINE,
        "input_label": domain.INPUT_LABEL,
        "scenarios": [
            {"id": s["id"], "title": s["title"], "why": s["why"]} for s in domain.SCENARIOS
        ],
        "questions": [q for q, _ in domain.EXPECTED_QUESTIONS],
    }


@app.post("/api/run")
def run(body: Run, request: Request) -> dict:
    if body.scenario not in engine.SCENARIOS_BY_ID:
        raise HTTPException(404, "unknown scenario")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return engine.run(body.scenario, visitor=visitor, question=body.question.strip())


@app.post("/api/ask")
def ask(body: Ask, request: Request) -> dict:
    if not body.question.strip():
        raise HTTPException(422, "empty question")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return engine.ask(body.question.strip(), visitor=visitor)


@app.get("/api/eval")
def eval_report() -> dict:
    return engine.evaluate()
