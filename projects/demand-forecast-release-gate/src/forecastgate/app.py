from __future__ import annotations

import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .data import PRODUCTS, day_date
from .pipeline import METHODS, Desk, pipeline_definition

app = FastAPI(title="Demand forecast release gate")
lock = threading.Lock()
desk = Desk()


class Run(BaseModel):
    feed: Literal["clean", "broken"] = "clean"


class Approval(BaseModel):
    version: int


class Weeks(BaseModel):
    market: Literal["steady", "shift"] = "steady"


class Invocation(BaseModel):
    product: int = 0


def state() -> dict:
    return {
        "today": str(day_date(desk.world.days - 1)),
        "products": [p[0] for p in PRODUCTS],
        "serving": desk.champion.number,
        "can_roll_back": len(desk.deployed) > 1,
        "versions": [
            {"version": v.number, "method": METHODS[v.model.method], "status": v.status, "note": v.note,
             "trained_to": str(day_date(v.model.train_end)),
             "cost_per_week": v.backtest["cost_per_week"], "error_pct": v.backtest["error_pct"]}
            for v in desk.versions
        ],
        "run": desk.last_run,
        "monitoring": desk.monitoring(),
        "events": desk.events[-8:][::-1],
    }


def act(action) -> dict:
    with lock:
        try:
            action()
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        return state()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/state")
def get_state() -> dict:
    with lock:
        return state()


@app.post("/api/pipeline/run")
def run_pipeline(body: Run) -> dict:
    return act(lambda: desk.run_pipeline(body.feed))


@app.post("/api/registry/approve")
def approve(body: Approval) -> dict:
    return act(lambda: desk.approve(body.version))


@app.post("/api/endpoint/rollback")
def rollback() -> dict:
    return act(lambda: desk.rollback())


@app.post("/api/orders/advance")
def advance(body: Weeks) -> dict:
    return act(lambda: desk.advance(body.market == "shift"))


@app.post("/api/reset")
def reset() -> dict:
    global desk
    with lock:
        desk = Desk()
        return state()


@app.post("/invocations")
def invocations(body: Invocation) -> dict:
    return forecast(body.product)


@app.get("/api/forecast")
def forecast(product: int = Query(0, ge=-len(PRODUCTS), le=1000)) -> dict:
    if not 0 <= product < len(PRODUCTS):
        raise HTTPException(422, f"product must be 0 to {len(PRODUCTS) - 1}")
    with lock:
        return desk.forecast(product)


@app.get("/api/pipeline-definition")
def definition() -> dict:
    return pipeline_definition()
