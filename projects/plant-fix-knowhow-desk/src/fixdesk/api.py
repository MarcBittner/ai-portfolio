"""Stateless: a visitor's added notes travel with each request and are never stored."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine, sample

app = FastAPI(title="Plant fix know-how desk", docs_url=None, redoc_url=None)
WEB = Path(__file__).parent / "web"
Machine = Literal["filler", "capper", "labeler", "packer"]


class Note(BaseModel):
    id: str = Field(max_length=40)
    date: str = Field("", max_length=20)
    machine: Machine
    symptom: str = Field(min_length=1, max_length=600)
    cause: str = Field("", max_length=600)
    fix: str = Field(min_length=1, max_length=600)
    check: str = Field("", max_length=600)
    safety: str = Field("", max_length=600)
    who: str = Field("you", max_length=60)


class Added(BaseModel):
    added: list[Note] = Field(default_factory=list, max_length=200)

    def notes(self) -> list[dict]:
        return sample.NOTES + [n.model_dump() for n in self.added]


class Search(Added):
    machine: Machine
    symptom: str = Field(min_length=3, max_length=300)


class Text(BaseModel):
    text: str = Field(min_length=3, max_length=2000)


class Csv(BaseModel):
    csv: str = Field(min_length=3, max_length=60000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/site")
def site():
    return {"machines": sample.MACHINES, "csv": sample.CSV, "questions": engine.QUESTIONS}


@app.post("/api/search")
def search(body: Search):
    return engine.search(body.notes(), body.machine, body.symptom)


@app.post("/api/structure")
def structure(body: Text):
    return engine.structure(body.text)


@app.post("/api/risk")
def risk(body: Added):
    return {"rows": engine.risk(body.notes())}


@app.post("/api/import")
def import_orders(body: Csv):
    out = engine.import_orders(body.csv)
    if "error" in out:
        raise HTTPException(422, out["error"])
    out["notes"] = out["notes"][:200]
    return out
