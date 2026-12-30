from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import core
from .content import CASES, DRUG, STATEMENTS

app = FastAPI(title="Medical information answer check")

Kind = Literal["adverse_event", "quality_complaint"]


class Answer(BaseModel):
    question: str = Field("", max_length=600)
    draft: str = Field("", max_length=2000)
    forwarded: list[Kind] = Field([], max_length=2)


class Release(Answer):
    reviewer: str = Field("", max_length=60)


class Gate(BaseModel):
    version: Literal["v1", "v2"] = "v1"
    min_supported: int = Field(100, ge=0, le=100)
    max_missed: int = Field(0, ge=0, le=20)


@app.exception_handler(core.Refused)
def refused(_: Request, e: core.Refused):
    return JSONResponse({"detail": str(e)}, status_code=409)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {"drug": DRUG, "cases": CASES, "statements": [dict(zip(("id", "topic", "status", "text"), s, strict=True)) for s in STATEMENTS]}


@app.post("/api/check")
def check(a: Answer):
    return core.check(a.question, a.draft, a.forwarded)


@app.post("/api/release")
def release(r: Release):
    return core.release(r.question, r.draft, r.reviewer, r.forwarded)


@app.post("/api/evaluate")
def evaluate(g: Gate):
    return core.evaluate(g.version, g.min_supported, g.max_missed)
