from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import problems
from .data import ACCEPTANCE, NOTES, PLATFORM, SITES
from .promote import evaluated_runs, promotion
from .tuning import verdict

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="finishing-cell-recipe-promoter", docs_url=None, redoc_url=None)


class NoteIn(BaseModel):
    text: str = Field(min_length=10, max_length=400)


class TuneIn(BaseModel):
    material: str
    ra: list[float] = Field(min_length=1, max_length=50)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "notes": len(NOTES)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/notes")
def notes() -> list[dict]:
    return [{**n, "site_name": SITES[n["site"]], "defined": problems.define(n["text"])} for n in NOTES]


@app.post("/api/note")
def note(body: NoteIn) -> dict:
    return problems.define(body.text)


@app.get("/api/runs")
def runs() -> list[dict]:
    return evaluated_runs()


@app.get("/api/promotion")
def promo() -> dict:
    return {"platform": PLATFORM, "acceptance": ACCEPTANCE, "decisions": promotion()}


@app.post("/api/tune")
def tune(body: TuneIn):
    if body.material not in ACCEPTANCE:
        return {"error": f"material must be one of {sorted(ACCEPTANCE)}"}
    return verdict(body.material, PLATFORM[body.material], body.ra)
