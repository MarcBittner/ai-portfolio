from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="Day one and last day desk")
STATIC = Path(__file__).parent / "static"


class Check(BaseModel):
    applied: list[str] = Field(default_factory=list, max_length=80)
    days_ahead: int = Field(default=0, ge=0, le=14)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/assess")
def assess(body: Check):
    return core.assess(body.applied, body.days_ahead)


@app.post("/api/evidence")
def evidence(body: Check):
    return PlainTextResponse(core.evidence(body.applied, body.days_ahead), media_type="text/csv")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
