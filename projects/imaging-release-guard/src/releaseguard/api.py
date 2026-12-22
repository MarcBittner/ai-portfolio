from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import drift, release

app = FastAPI(title="imaging-release-guard")
INDEX = Path(__file__).parent / "static" / "index.html"


class DriftIn(BaseModel):
    reverted: list[str] = []


class ReleaseIn(DriftIn):
    service: Literal["order-intake", "scheduling", "imaging-gateway", "report-delivery"]
    scenario: Literal["clean", "errors", "latency", "stalled"]
    strategy: Literal["canary", "bluegreen"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(INDEX)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/pathway")
def pathway() -> dict:
    return {"services": release.SERVICES, "scenarios": release.SCENARIOS, "drift": drift.check(set())}


@app.post("/api/drift")
def check_drift(body: DriftIn) -> dict:
    return drift.check(set(body.reverted))


@app.post("/api/release")
def run_release(body: ReleaseIn) -> dict:
    return release.run(body.service, body.scenario, body.strategy, set(body.reverted))
