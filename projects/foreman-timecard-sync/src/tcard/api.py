from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from tcard import core

app = FastAPI(title="Foreman time card", docs_url=None, redoc_url=None, openapi_url=None)
Worker = Literal["Ana", "Ben", "Cruz", "Dee"]
Code = Literal["2100", "3000", "3300", "4100"]


class Note(BaseModel):
    text: str = Field(min_length=1, max_length=600)


class Line(BaseModel):
    worker: Worker
    code: Code
    hours: float = Field(gt=0, le=core.DAY_MAX)


class OfficeLine(Line):
    version: int = Field(ge=1)


class Op(Line):
    id: str = Field(min_length=1, max_length=64)
    base: int = Field(ge=0)


class Batch(BaseModel):
    office: list[OfficeLine] = Field(max_length=16)
    ops: list[Op] = Field(max_length=32)
    applied: list[str] = Field(max_length=500)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/setup")
def setup():
    return {"crew": core.CREW, "codes": core.CODES}


@app.post("/api/parse")
def parse(note: Note):
    return core.parse(note.text)


@app.post("/api/sync")
def sync(batch: Batch):
    d = batch.model_dump()
    return core.sync(d["office"], d["ops"], d["applied"])
