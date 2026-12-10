from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, lineage, pipeline

app = FastAPI(title="Contribution pipeline: freshness and PII lineage")
STATIC = Path(__file__).parent / "static"


class Run(BaseModel):
    scenario: str = "steady"
    safeguards: bool = True


class Ask(Run):
    question: str = Field(max_length=300)
    role: str = "ai_agent"


def _check(body: Run) -> None:
    if body.scenario not in pipeline.SCENARIOS:
        raise HTTPException(422, "unknown scenario")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/scenarios")
def scenarios() -> dict:
    return pipeline.SCENARIOS


@app.post("/api/run")
def run(body: Run) -> dict:
    _check(body)
    return {"pipeline": pipeline.run(body.scenario, body.safeguards),
            "lineage": lineage.board(body.scenario, body.safeguards)}


@app.post("/api/triage")
def triage(body: Run, x_visitor_id: str = Header("")) -> dict:
    _check(body)
    return agent.triage(body.scenario, body.safeguards, visitor=x_visitor_id[:64])


@app.post("/api/ask")
def ask(body: Ask, x_visitor_id: str = Header("")) -> dict:
    _check(body)
    if body.role not in lineage.CONSUMERS:
        raise HTTPException(422, "unknown role")
    return agent.ask(body.question, body.role, body.scenario, body.safeguards,
                     visitor=x_visitor_id[:64])
