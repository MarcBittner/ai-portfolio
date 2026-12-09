from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from devsync import __version__
from devsync.sim import FW_MIN, REGIONS, World

HERE = Path(__file__).parent
app = FastAPI(title="offline-first-device-sync-lab", version=__version__)
world = World()


class Reset(BaseModel):
    seed: int = 7
    dedupe: bool = True


class Cmd(BaseModel):
    kind: str
    target: str = "all"
    ttl: int = Field(default=12, ge=1, le=200)


class Tick(BaseModel):
    n: int = Field(default=1, ge=1, le=50)


class Cut(BaseModel):
    region: str
    on: bool


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "devices": len(world.devices)}


@app.get("/api/options")
def options() -> dict:
    return {"kinds": list(FW_MIN), "regions": REGIONS}


@app.get("/api/state")
def state() -> dict:
    return world.summary()


@app.post("/api/reset")
def reset(b: Reset) -> dict:
    global world
    world = World(b.seed, dedupe=b.dedupe)
    return world.summary()


@app.post("/api/command")
def command(b: Cmd) -> dict:
    if b.kind not in FW_MIN or b.target not in ["all", *REGIONS]:
        raise HTTPException(422, "unknown command kind or target")
    world.command(b.kind, b.target, b.ttl)
    return world.summary()


@app.post("/api/tick")
def tick(b: Tick) -> dict:
    for _ in range(b.n):
        world.tick()
    return world.summary()


@app.post("/api/partition")
def partition(b: Cut) -> dict:
    if b.region not in REGIONS:
        raise HTTPException(422, "unknown region")
    (world.cut.add if b.on else world.cut.discard)(b.region)
    return world.summary()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
