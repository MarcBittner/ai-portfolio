from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from . import engine

app = FastAPI(title="Containment clock desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    threshold: int = Field(ge=1, le=100000)
    mode: Literal["auto", "approve", "ticket"]
    option: bool


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cross: Rule
    assist: Rule
    keys: Rule


class Run(BaseModel):
    settings: Settings
    ack: int = Field(ge=2, le=240)
    target: int = Field(ge=1, le=1440)


class Best(BaseModel):
    ack: int = Field(ge=2, le=240)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/api/setup")
def setup():
    return {"rules": engine.RULES, "modes": engine.MODES, "inherited": engine.INHERITED, "events": engine.EVENTS}


@app.post("/api/run")
def run(body: Run):
    return engine.run(body.settings.model_dump(), body.ack, body.target)


@app.post("/api/best")
def best(body: Best):
    settings, tried = engine.best(body.ack)
    return {"settings": settings, "tried": tried}
