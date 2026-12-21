from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import data
from .service import desk

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_):
    threading.Thread(target=desk, daemon=True).start()
    yield


app = FastAPI(title="Subscriber churn and survival desk", lifespan=lifespan)


class Drift(BaseModel):
    scenario: str


@app.get("/health", response_class=PlainTextResponse)
def health():
    return "ok"


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/overview")
def overview():
    return desk().overview()


@app.get("/api/at-risk")
def at_risk(limit: int = 8):
    return desk().at_risk(max(1, min(limit, 25)))


@app.get("/api/uplift")
def uplift():
    return desk().uplift_table()


@app.get("/api/monitoring")
def monitoring():
    return desk().monitoring()


@app.post("/api/drift")
def drift(body: Drift):
    if body.scenario not in data.SHIFTS:
        raise HTTPException(422, "unknown scenario")
    return desk().set_drift(body.scenario)


@app.post("/api/reset")
def reset():
    return desk().reset()


@app.post("/api/retrain")
def retrain():
    return desk().retrain()
