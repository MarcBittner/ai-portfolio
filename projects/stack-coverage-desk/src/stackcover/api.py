from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from . import engine, policy

app = FastAPI(title="Stack coverage desk")
PAGE = Path(__file__).parent / "static" / "index.html"
Stack = Literal[tuple(engine.STACKS)]


class Fix(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stack: Stack
    fix: Literal["hosted", "separate"]


class Control(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stack: Stack
    layer: Literal[tuple(engine.LAYERS)]
    value: int = Field(ge=0, le=2)


class State(BaseModel):
    model_config = ConfigDict(extra="forbid")
    weeks: int = Field(default=20, ge=0, le=200)
    fixes: list[Fix] = Field(default=[], max_length=50)
    controls: list[Control] = Field(default=[], max_length=200)


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=20000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/api/setup")
def setup():
    return {"layers": engine.LAYERS, "states": engine.STATES, "sample": policy.SAMPLE}


@app.post("/api/state")
def state(body: State):
    return engine.state(body.weeks, [(f.stack, f.fix) for f in body.fixes], [(c.stack, c.layer, c.value) for c in body.controls])


@app.post("/api/policy")
def check_policy(body: Policy):
    return policy.review(body.text)
