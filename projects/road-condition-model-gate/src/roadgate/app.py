from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import data, model

app = FastAPI(title="Road condition model gate")
INDEX = Path(__file__).parent / "static" / "index.html"


class Goals(BaseModel):
    min_recall: float = Field(0.85, ge=0.5, le=0.97)
    min_precision: float = Field(0.65, ge=0, le=1)
    capacity: int = Field(440, ge=1, le=5000)
    min_district_recall: float = Field(0.80, ge=0, le=1)


class MonitorRequest(BaseModel):
    goals: Goals = Goals()
    scenario: Literal["same_equipment", "new_camera"] = "same_equipment"


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(INDEX)


@app.get("/api/intake")
def intake() -> dict:
    info = model.prepared()
    clean = info["clean"]
    return {
        "received": info["raw_rows"],
        "accepted": len(clean),
        "rejected": info["rejected"],
        "split": {k: len(v) for k, v in info["split"].items()},
        "districts": {d: int((clean.district == d).sum()) for d in data.DISTRICTS},
        "features": list(data.LABELS.values()),
    }


@app.post("/api/evaluate")
def evaluate(goals: Goals) -> dict:
    return model.evaluate(goals.model_dump())


@app.post("/api/monitor")
def monitor(request: MonitorRequest) -> dict:
    result = model.monitor(request.goals.model_dump(), request.scenario)
    if result is None:
        raise HTTPException(409, "No model passes the release test, so there is nothing to monitor.")
    return result


@app.post("/api/brief", response_class=PlainTextResponse)
def brief(goals: Goals) -> str:
    return model.brief(goals.model_dump())
