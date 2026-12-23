from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import bench, incident
from .attacks import QUERY_LIMIT, flag_threshold
from .data import patients
from .model import RiskModel

STATIC = Path(__file__).with_name("static")
app = FastAPI(title="Patient risk model attack bench")
revoked: set[str] = set()
used: dict[str, int] = {}


@lru_cache(maxsize=1)
def cache() -> dict:
    return bench.load()


@lru_cache(maxsize=1)
def live_model() -> tuple[RiskModel, float]:
    model = RiskModel(*patients(4000, seed=1))
    return model, flag_threshold(model.score(patients(3000, seed=3)[0]))


class Patient(BaseModel):
    age: float = Field(ge=40, le=95)
    admissions_12m: float = Field(ge=0, le=6)
    er_visits_12m: float = Field(ge=0, le=8)
    chronic_conditions: float = Field(ge=0, le=9)
    a1c: float = Field(ge=4.5, le=13)
    systolic_bp: float = Field(ge=95, le=200)
    medications: float = Field(ge=0, le=18)
    missed_visits: float = Field(ge=0, le=6)
    falls: float = Field(ge=0, le=4)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/bench")
def get_bench(controls: str = "") -> dict:
    on = {c for c in controls.split(",") if c}
    if on - set(bench.IDS):
        raise HTTPException(422, "unknown control")
    return bench.results(cache(), on, date.today())


@app.post("/api/score")
def score(patient: Patient, x_api_key: str = Header(min_length=1, max_length=40)) -> dict:
    """The hardened endpoint: a band instead of a score, a daily limit, and revocable keys."""
    if x_api_key in revoked:
        raise HTTPException(403, "key revoked")
    if used.get(x_api_key, 0) >= QUERY_LIMIT:
        raise HTTPException(429, "daily limit reached")
    if len(used) >= 1000 and x_api_key not in used:
        used.clear()
    used[x_api_key] = used.get(x_api_key, 0) + 1
    model, cut = live_model()
    x = np.array([list(patient.model_dump().values())])
    return {"band": "high" if model.score(x)[0] >= cut else "not high"}


@app.get("/api/incident")
def get_incident() -> dict:
    rows = incident.detect()
    return {"keys": [{**r, "revoked": r["key"] in revoked} for r in rows]}


@app.post("/api/incident/{key}/revoke")
def revoke(key: str) -> dict:
    row = next((r for r in incident.detect() if r["key"] == key and r["alert"]), None)
    if row is None:
        raise HTTPException(404, "no open alert for that key")
    revoked.add(key)
    return {"record": incident.record(row)}


@app.post("/api/reset")
def reset() -> dict:
    revoked.clear()
    used.clear()
    return {"status": "reset"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
