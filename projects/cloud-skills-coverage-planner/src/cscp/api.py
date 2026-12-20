from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import engine

app = FastAPI(title="cloud-skills-coverage-planner")
STATIC = Path(__file__).parent / "static"


class Payload(BaseModel):
    platform: str = "Your platform"
    components: list[dict]
    team: list[dict]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def sample():
    return engine.SAMPLE


@app.get("/api/catalog")
def catalog():
    return {"certs": engine.CERTS, "skills": engine.SKILLS}


@app.post("/api/analyze")
def analyze(p: Payload):
    try:
        return engine.analyze(p.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
