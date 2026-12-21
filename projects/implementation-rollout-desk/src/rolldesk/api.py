from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .data import SAMPLE_AGS
from .engine import check_import, customer_note, portfolio

app = FastAPI(title="implementation-rollout-desk")
STATIC = Path(__file__).parent / "static"


class ImportIn(BaseModel):
    text: str = Field(max_length=200_000)
    format: str = Field(default="ags", pattern="^(ags|csv)$")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/portfolio")
def api_portfolio():
    return portfolio()


@app.get("/api/note/{impl_id}")
def api_note(impl_id: str):
    try:
        return customer_note(impl_id)
    except KeyError:
        raise HTTPException(404, "unknown implementation") from None


@app.get("/api/sample-import")
def api_sample():
    return {"format": "ags", "text": SAMPLE_AGS}


@app.post("/api/import-check")
def api_import(body: ImportIn):
    return check_import(body.text, body.format)
