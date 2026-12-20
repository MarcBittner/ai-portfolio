from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import model
from .data import INITIATIVES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Financial product security design desk")


class Inputs(BaseModel):
    initiative_id: str
    volume_x: float = Field(1.0, ge=0.1, le=10)
    fraud_x: float = Field(1.0, ge=0.1, le=10)
    deadline_weeks: int | None = Field(None, ge=1, le=52)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/initiatives")
def initiatives():
    return [{"id": k, "name": v["name"], "pitch": v["pitch"], "deadline_weeks": v["deadline_weeks"]}
            for k, v in INITIATIVES.items()]


@app.post("/api/analyze")
def analyze(body: Inputs):
    try:
        return model.analyze(body.initiative_id, body.volume_x, body.fraud_x, body.deadline_weeks)
    except KeyError:
        raise HTTPException(404, "unknown initiative") from None


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
