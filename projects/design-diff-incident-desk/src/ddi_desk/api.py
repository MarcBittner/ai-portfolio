from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import codereview, design, incident

app = FastAPI(title="design-diff-incident-desk")
STATIC = Path(__file__).parent / "static"


class DesignIn(BaseModel):
    facts: dict


class DiffIn(BaseModel):
    diff: list[tuple[str, str]]


class LogIn(BaseModel):
    log: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return {"design": design.SAMPLES, "diff": codereview.SAMPLES, "incident": incident.SAMPLES}


@app.post("/api/design")
def review_design(body: DesignIn):
    return design.review(body.facts)


@app.post("/api/diff")
def review_diff(body: DiffIn):
    return {"comments": codereview.review(body.diff)}


@app.post("/api/incident")
def analyse_incident(body: LogIn):
    return incident.analyse(body.log)
