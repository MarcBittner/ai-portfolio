from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .pipeline import Service

app = FastAPI(title="delivery-exception-distiller")
svc = Service()
STATIC = Path(__file__).parent / "static"


class Train(BaseModel):
    fine_tune: bool = True


class Note(BaseModel):
    note: str = Field(min_length=2, max_length=300)


class Traffic(BaseModel):
    kind: str = Field(pattern="^(normal|drift)$")


def guarded(fn, *args):
    try:
        return fn(*args)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return svc.state()


@app.get("/api/report")
def report(notes_per_day: int = 20000, cost_per_wrong_route: float = 4.0):
    if not (0 < notes_per_day <= 10_000_000 and 0 <= cost_per_wrong_route <= 10_000):
        raise HTTPException(422, "inputs out of range")
    return svc.report({"notes_per_day": notes_per_day, "cost_per_wrong_route": cost_per_wrong_route})


@app.post("/api/train")
def train(body: Train):
    return svc.fit(body.fine_tune)


@app.post("/api/ship")
def ship():
    return guarded(svc.ship)


@app.post("/api/rollback")
def rollback():
    return guarded(svc.rollback)


@app.post("/api/classify")
def classify(body: Note):
    return svc.classify(body.note)


@app.post("/api/traffic")
def traffic(body: Traffic):
    return svc.traffic(body.kind)


@app.post("/api/corrections")
def corrections():
    return guarded(svc.add_corrections)


@app.post("/api/reset")
def reset():
    svc.reset()
    return svc.state()
