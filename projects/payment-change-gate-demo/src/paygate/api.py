from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import gate
from .samples import SAMPLES

app = FastAPI(title="Payment change gate", docs_url=None, redoc_url=None)
INDEX = Path(__file__).parent / "static" / "index.html"


class Facts(BaseModel):
    significant: bool = True
    design_note: bool = False
    checklist: bool = False
    second_reviewer: bool = False
    failure_tests: bool = False
    training: bool = False
    supported: str = Field("", max_length=200)
    tested: str = Field("", max_length=200)
    open_critical: int = Field(0, ge=0, le=999)
    open_high: int = Field(0, ge=0, le=999)


class Change(BaseModel):
    title: str = Field("Untitled change", max_length=120)
    code: str = Field(..., max_length=20000)
    facts: Facts = Facts()
    waivers: dict[str, str] = Field(default_factory=dict, max_length=30)


@app.get("/")
def index():
    return FileResponse(INDEX, headers={"Cache-Control": "no-store"})


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/samples")
def samples():
    return SAMPLES


@app.post("/api/check")
def check(change: Change):
    return gate.check(change.title, change.code, change.facts.model_dump(), change.waivers)
