from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import db, service
from .models import INTENTS

app = FastAPI(title="Guest messaging agent gate")
PAGE = Path(__file__).with_name("static") / "index.html"


class Message(BaseModel):
    reservation: str = Field(pattern=r"^HL-\d{4}$")
    message: str = Field(min_length=1, max_length=400)
    model: str | None = None
    lose_reply: bool = False


class Decision(BaseModel):
    approve: bool


class Case(BaseModel):
    intent: Literal[INTENTS]
    outcome: Literal["done", "approval", "answered", "handoff"]


@app.exception_handler(service.Refused)
def refused(_, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(KeyError)
def unknown(_, exc):
    return JSONResponse({"detail": f"Not found: {exc}"}, status_code=404)


@app.get("/health")
def health():
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/api/state")
def state():
    return service.state()


@app.post("/api/messages")
def messages(m: Message):
    return service.send(m.reservation, m.message, m.model, 1 if m.lose_reply else 0)


@app.post("/api/messages/{run_id}/decision")
def decision(run_id: int, d: Decision):
    return service.decide(run_id, d.approve)


@app.post("/api/messages/{run_id}/case")
def case(run_id: int, c: Case):
    service.add_case(run_id, c.intent, c.outcome)
    return {"ok": True}


@app.post("/api/evals/{model}")
def evaluate(model: str):
    service.evaluate(model)
    return service.state()["reports"][model]


@app.post("/api/promote/{model}")
def promote(model: str):
    service.promote(model)
    return {"live": model}


@app.post("/api/reset")
def reset():
    service.reset()
    return {"ok": True}
