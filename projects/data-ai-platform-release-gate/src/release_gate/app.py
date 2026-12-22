from datetime import date
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import assistant, controls, gate, render, replay
from .spec import DRAFT, TEMPLATE, Spec, digest

app = FastAPI(title="Data and AI platform release gate")
PAGE = Path(__file__).parent / "static" / "index.html"


class Promotion(BaseModel):
    spec: Spec
    current: str = Field("dev", pattern="^(dev|staging|prod)$")
    evidence: dict[str, str] = {}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/presets")
def presets():
    return {"draft": DRAFT.model_dump(), "template": TEMPLATE.model_dump()}


@app.post("/api/review")
def review(spec: Spec):
    return {
        "version": digest(spec),
        "files": render.files(spec),
        "findings": controls.findings(spec, date.today()),
    }


@app.post("/api/replay")
def run_replay(spec: Spec):
    return {"version": digest(spec), **replay.drill(spec)}


@app.post("/api/assistant")
def run_assistant(spec: Spec):
    return {"version": digest(spec), **assistant.regression(spec)}


@app.post("/api/promote")
def promote(body: Promotion):
    return gate.promote(body.spec, body.current, body.evidence, date.today())
