from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .model import Estate, Refused

app = FastAPI(title="AWS commitment and cutover desk")
app.state.estate = Estate()
STATIC = Path(__file__).parent / "static"
Slip = Query(0, ge=0, le=12)


class Gate(BaseModel):
    gate: str
    done: bool


class Cutover(BaseModel):
    exception: str = Field("", max_length=200)


class Saving(BaseModel):
    applied: bool


def apply(change, slip: int) -> dict:
    try:
        change(app.state.estate)
    except Refused as e:
        raise HTTPException(409, str(e)) from e
    except KeyError as e:
        raise HTTPException(404, f"unknown id {e}") from e
    return app.state.estate.snapshot(slip)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(slip: int = Slip) -> dict:
    return app.state.estate.snapshot(slip)


@app.post("/api/services/{sid}/gates")
def gates(sid: str, body: Gate, slip: int = Slip) -> dict:
    return apply(lambda e: e.set_gate(sid, body.gate, body.done), slip)


@app.post("/api/services/{sid}/cutover")
def cutover(sid: str, body: Cutover, slip: int = Slip) -> dict:
    return apply(lambda e: e.cut_over(sid, body.exception), slip)


@app.post("/api/services/{sid}/rollback")
def rollback(sid: str, slip: int = Slip) -> dict:
    return apply(lambda e: e.roll_back(sid), slip)


@app.post("/api/savings/{key}")
def saving(key: str, body: Saving, slip: int = Slip) -> dict:
    return apply(lambda e: e.set_saving(key, body.applied), slip)


@app.post("/api/reset")
def reset(slip: int = Slip) -> dict:
    app.state.estate = Estate()
    return app.state.estate.snapshot(slip)
