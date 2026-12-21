from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .core import SCENARIOS, Capacity, Decision, capacity, decision_record, evaluate
from .ui import PAGE

app = FastAPI(title="AI platform decision ledger")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return PAGE


@app.get("/api/scenarios")
def scenarios() -> dict:
    return SCENARIOS


class Request(BaseModel):
    decision: Decision
    capacity: Capacity | None = None


@app.post("/api/evaluate")
def run(req: Request) -> dict:
    try:
        result = evaluate(req.decision)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    cap = capacity(req.capacity) if req.capacity else None
    return {"result": result, "capacity": cap, "record": decision_record(req.decision, result, cap)}
