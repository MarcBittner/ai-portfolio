import datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from regate import __version__, core, pipeline
from regate.data import RELEASES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="release-evidence-gate", version=__version__, docs_url=None, redoc_url=None)


class ExceptionIn(BaseModel):
    finding: str = Field(max_length=40)
    approver: str = Field(default="", max_length=60)
    reason: str = Field(default="", max_length=400)
    days: int = 0


class EvaluateIn(BaseModel):
    release: str = Field(max_length=40)
    env: str = Field(max_length=10)
    fixed: list[str] = Field(default_factory=list, max_length=500)
    exceptions: list[ExceptionIn] = Field(default_factory=list, max_length=100)
    reports: list[str] = Field(default_factory=list, max_length=3)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/releases")
def releases():
    return [{"id": k, "name": v["name"], "about": v["about"], "author": v["author"]} for k, v in RELEASES.items()]


@app.post("/api/evaluate")
def evaluate(body: EvaluateIn):
    try:
        return core.evaluate(body.release, body.env, set(body.fixed), [e.model_dump() for e in body.exceptions],
                             body.reports, datetime.date.today().isoformat())
    except core.BadInput as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/pipeline")
def template(release: str, platform: Literal["azure", "github"] = "azure"):
    if release not in RELEASES:
        raise HTTPException(404, "unknown release")
    return {"yaml": pipeline.render(RELEASES[release]["kind"], platform)}
