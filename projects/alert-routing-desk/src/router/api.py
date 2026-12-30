from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from router import engine, evaluate
from router.world import SCENARIOS, SERVICES, TEAMS

app = FastAPI(title="Alert routing desk", docs_url=None, redoc_url=None)


class Route(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alerts: str = Field(max_length=4000)
    threshold: float = Field(engine.DEFAULT_THRESHOLD, ge=0, le=1)


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alerts: str = Field(max_length=4000)
    fingerprint: str = Field(max_length=12)
    approved_by: str = Field(max_length=60)
    threshold: float = Field(engine.DEFAULT_THRESHOLD, ge=0, le=1)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/world")
def world():
    return {"scenarios": SCENARIOS, "services": {s: {"team": TEAMS[t], "calls": d} for s, (t, d) in SERVICES.items()}}


@app.post("/api/route")
def route(body: Route):
    try:
        return {"incidents": engine.route(body.alerts, body.threshold)}
    except engine.BadInput as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/run")
def run(body: Approval):
    try:
        return engine.run_fix(body.alerts, body.fingerprint, body.approved_by, body.threshold)
    except engine.BadInput as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/score")
def score(threshold: float = engine.DEFAULT_THRESHOLD):
    if not 0 <= threshold <= 1:
        raise HTTPException(422, "threshold: between 0 and 1")
    return evaluate.evaluate(threshold)
