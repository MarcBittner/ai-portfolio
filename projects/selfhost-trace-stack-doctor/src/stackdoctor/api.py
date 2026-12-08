from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine, llm

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="selfhost-trace-stack-doctor", docs_url=None, redoc_url=None)


class ScenarioIn(BaseModel):
    scenario: str


class ExplainIn(ScenarioIn):
    audience: str = "user"


class ValidateIn(BaseModel):
    compose: str = Field(max_length=8000)


def _sc(sid: str) -> dict:
    if sid not in data.scenarios():
        raise HTTPException(404, "unknown scenario")
    return data.get(sid)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "scenarios": len(data.scenarios())}


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    return [{"id": s["id"], "name": s["name"], "situation": s["situation"]} for s in data.scenarios().values()]


@app.post("/api/run")
def run(body: ScenarioIn) -> dict:
    c = _sc(body.scenario)
    return {"id": c["id"], "name": c["name"], "who": c["who"], "compose": c["compose"], "logs": c["logs"], "profile": c["profile"], **engine.run(c)}


@app.post("/api/validate")
def validate(body: ValidateIn) -> dict:
    return engine.validate(body.compose)


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request) -> dict:
    if body.audience not in llm.AUDIENCES:
        raise HTTPException(422, "unknown audience")
    c = _sc(body.scenario)
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    e = llm.explain(engine.facts(c, engine.run(c)), body.audience, visitor.split(",")[0].strip())
    return {"text": e.text, "tier": e.tier, "label": e.label, "grounded": e.grounded}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
