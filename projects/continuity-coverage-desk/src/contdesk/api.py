from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field, field_validator

from . import core
from .records import PEOPLE

app = FastAPI(title="Continuity and coverage desk")
STATIC = Path(__file__).parent / "static"


class Plan(BaseModel):
    planned: list[str] = Field(default_factory=list, max_length=60)

    @field_validator("planned")
    @classmethod
    def known_gaps(cls, value):
        unknown = sorted(set(value) - {g["id"] for g in core.gaps()})
        if unknown:
            raise ValueError(f"unknown gap: {unknown[0][:40]}")
        return value


class Check(Plan):
    out: list[str] = Field(default_factory=list, max_length=len(PEOPLE))

    @field_validator("out")
    @classmethod
    def known_people(cls, value):
        unknown = sorted(set(value) - set(PEOPLE))
        if unknown:
            raise ValueError(f"unknown person: {unknown[0][:40]}")
        return value


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/assess")
def assess(body: Check):
    return core.assess(body.planned, body.out)


@app.post("/api/report")
def report(body: Plan):
    return PlainTextResponse(core.report(body.planned))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
