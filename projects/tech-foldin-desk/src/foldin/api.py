from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="Tech fold-in desk")


class Choice(BaseModel):
    action: Literal["retire", "keep", "undecided"] = "undecided"
    move: date | None = None


class Ask(BaseModel):
    businesses: list[str] = Field(default_factory=list, max_length=5)
    choices: dict[str, Choice] = Field(default_factory=dict, max_length=40)


@app.exception_handler(core.Refused)
def refused(_: Request, e: core.Refused):
    return JSONResponse({"detail": str(e)}, status_code=422)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/plan")
def plan(a: Ask):
    return core.plan(a.businesses, {k: v.model_dump() for k, v in a.choices.items()})
