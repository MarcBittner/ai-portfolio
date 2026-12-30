from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="Compliance evidence collector")
STATIC = Path(__file__).parent / "static"


class Action(BaseModel):
    type: Literal["collect", "fix", "close", "outage"]
    ticket: str | None = Field(None, max_length=12)


class Session(BaseModel):
    actions: list[Action] = Field(default_factory=list, max_length=core.MAX_ACTIONS)


class Pack(Session):
    tenant: Literal["aster", "birch", "cedar"]


def _desk(session):
    return core.replay([a.model_dump() for a in session.actions])


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/state")
def state(body: Session):
    return _desk(body).view()


@app.post("/api/pack")
def pack(body: Pack):
    return _desk(body).pack(body.tenant)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
