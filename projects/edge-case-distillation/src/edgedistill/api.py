from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .loop import Loop

STATIC = Path(__file__).parent / "static"
lock = Lock()
state: dict = {}


@asynccontextmanager
async def lifespan(_: FastAPI):
    state["loop"] = Loop()
    yield


app = FastAPI(title="Edge-case distillation", lifespan=lifespan)


class Round(BaseModel):
    strategy: Literal["targeted", "random"] = "targeted"


class Query(BaseModel):
    event: int
    condition: Literal["day", "night", "rain"] | None = None


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/state")
def get_state():
    with lock:
        return state["loop"].state()


@app.post("/round")
def run_round(body: Round):
    with lock:
        try:
            added = state["loop"].step(body.strategy)
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        return state["loop"].state() | {"added": added}


@app.post("/search")
def search(body: Query):
    with lock:
        try:
            return state["loop"].search(body.event, body.condition)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e


@app.post("/reset")
def reset():
    with lock:
        state["loop"].reset()
        return state["loop"].state()
