from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .data import RULES
from .engine import portfolio

WEB = Path(__file__).parent / "web"
KNOWN = {r.key for r in RULES}

app = FastAPI(title="Quoting consolidation desk")


class Plan(BaseModel):
    captured: list[str] = Field(default_factory=list, max_length=len(KNOWN))


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/replay")
def replay(plan: Plan) -> dict:
    unknown = sorted(set(plan.captured) - KNOWN)
    if unknown:
        raise HTTPException(422, f"unknown rule: {', '.join(unknown)}")
    return portfolio(set(plan.captured))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
