from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine
from .data import SITES, UNIT_PARTS

app = FastAPI(title="US release gate", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "web" / "index.html"


class Ask(BaseModel):
    site: str = "coast"
    changes: list[dict] = Field(default_factory=list, max_length=60)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/start")
def start():
    return {"sites": {k: v["name"] for k, v in SITES.items()}, "parts": UNIT_PARTS}


@app.post("/api/check")
def check(ask: Ask):
    try:
        return engine.check(ask.site, ask.changes)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
