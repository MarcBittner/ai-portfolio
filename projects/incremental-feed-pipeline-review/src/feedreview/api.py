from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import domain, engine

STATIC = Path(__file__).parent / "static"
app = FastAPI(title=domain.TITLE)
BY_ID = {s["id"]: s for s in domain.SCENARIOS}


class Run(BaseModel):
    scenario: str = ""
    artifact: str = Field(default="", max_length=8000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta() -> dict:
    return {"title": domain.TITLE, "tagline": domain.TAGLINE, "input_label": domain.INPUT_LABEL,
            "scenarios": [{"id": s["id"], "title": s["title"], "why": s["why"],
                           "artifact": s["artifact"]} for s in domain.SCENARIOS]}


@app.post("/api/run")
def run(body: Run, request: Request) -> dict:
    if body.scenario and body.scenario not in BY_ID:
        raise HTTPException(404, "unknown scenario")
    artifact = body.artifact or (BY_ID[body.scenario]["artifact"] if body.scenario else "")
    if not artifact.strip():
        raise HTTPException(422, "empty input")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return engine.run(BY_ID.get(body.scenario, {}), artifact, visitor)


@app.get("/api/eval")
def eval_report() -> dict:
    return engine.evaluate()
