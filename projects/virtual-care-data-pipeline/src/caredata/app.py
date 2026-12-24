import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine


def warm_guided_path():
    """Small hosts build slowly, so build the states of the README walk ahead of the first visitor."""
    drops = ["claims_format", "visit_replay", "device_clock"]
    engine.run(drops[:1])
    engine.run(drops[:1], 2)
    engine.run(drops[:2], 2)
    engine.run(drops[:2], 2, ["dedupe_visits"])
    engine.run(drops, 2, ["dedupe_visits"])


@asynccontextmanager
async def lifespan(_app):
    engine.run([])
    threading.Thread(target=warm_guided_path, daemon=True).start()
    yield


app = FastAPI(title="Virtual care data pipeline", lifespan=lifespan)
INDEX = Path(__file__).parent / "static" / "index.html"


class State(BaseModel):
    deliveries: list[str] = Field(default_factory=list, max_length=3)
    claims_version: int = 1
    rules: list[str] = Field(default_factory=list, max_length=4)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.post("/api/run")
def run(state: State):
    return engine.run(state.deliveries, state.claims_version, state.rules)


@app.get("/api/lineage")
def lineage():
    return engine.lineage()
