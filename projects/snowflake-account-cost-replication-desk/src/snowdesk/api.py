from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import domain, engine

STATIC = Path(__file__).parent / "static"
app = FastAPI(title=domain.TITLE)


class Run(BaseModel):
    kind: str = "account"
    artifact: str = Field(default="", max_length=8000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta() -> dict:
    return {"title": domain.TITLE, "tagline": domain.TAGLINE, "kinds": domain.KINDS,
            "scenarios": [{"id": s["id"], "kind": s["kind"], "title": s["title"], "why": s["why"],
                           "artifact": s["artifact"]} for s in domain.SCENARIOS]}


@app.post("/api/run")
def run(body: Run, request: Request) -> dict:
    if body.kind not in domain.KINDS:
        raise HTTPException(404, "unknown kind")
    if not body.artifact.strip():
        raise HTTPException(422, "empty input")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return engine.run(body.kind, body.artifact, visitor)


@app.get("/api/eval")
def eval_report() -> dict:
    return engine.evaluate()
