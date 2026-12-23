import os
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import commissioning
from .floor import Floor
from .model import trained
from .routing import BadTelegram

Carrier = Literal["Ground", "Air", "Freight"]
Divert = Literal["D1", "D2", "D3", "D4"]


class Tick(BaseModel):
    minutes: int = Field(ge=1, le=600)


class Jam(BaseModel):
    lane: Divert
    minutes: int = Field(ge=1, le=60)


class Settings(BaseModel):
    policy: Literal["cutoff", "largest"] | None = None
    flex: Carrier | Literal["off"] | None = None


class Mapping(BaseModel):
    Ground: Divert
    Air: Divert
    Freight: Divert


class Telegram(BaseModel):
    telegram: str = Field(max_length=120)
    mapping: Mapping


app = FastAPI(title="Wave release and sorter control")
_floors: OrderedDict[str, Floor] = OrderedDict()
_lock = threading.Lock()
MAX_SESSIONS = 100


def with_floor(session: str, change=None, fresh=False):
    with _lock:
        floor = None if fresh else _floors.get(session)
        if floor is None:
            floor = Floor(model=trained()[0])
            # The shift opens with the habit the screen is there to catch.
            floor.policy = "largest"
        _floors[session] = floor
        _floors.move_to_end(session)
        while len(_floors) > MAX_SESSIONS:
            _floors.popitem(last=False)
        if change:
            change(floor)
        return floor.snapshot()


Session = Header(default="shared", alias="x-session", max_length=64)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/model")
def model_score():
    return trained()[1]


@app.get("/api/floor")
def get_floor(session: str = Session):
    return with_floor(session)


@app.post("/api/floor/reset")
def reset(session: str = Session):
    return with_floor(session, fresh=True)


@app.post("/api/floor/tick")
def tick(body: Tick, session: str = Session):
    return with_floor(session, lambda f: f.tick(body.minutes))


@app.post("/api/floor/jam")
def jam(body: Jam, session: str = Session):
    return with_floor(session, lambda f: f.jam(body.lane, body.minutes))


@app.post("/api/floor/settings")
def settings(body: Settings, session: str = Session):
    def change(floor):
        if body.policy:
            floor.set_policy(body.policy)
        if body.flex:
            floor.set_flex(None if body.flex == "off" else body.flex)

    return with_floor(session, change)


@app.get("/api/commissioning")
def site():
    return {"drawing": commissioning.DRAWING, "loaded": commissioning.AS_LOADED}


@app.post("/api/commissioning/checkout")
def checkout(body: Mapping):
    results = commissioning.run_checkout(body.model_dump())
    return {"results": results, "passed": sum(r["passed"] for r in results), "total": len(results)}


@app.post("/api/commissioning/telegram")
def telegram(body: Telegram):
    try:
        return commissioning.make_router(body.mapping.model_dump()).route(body.telegram)
    except BadTelegram as error:
        raise HTTPException(422, str(error)) from error


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
