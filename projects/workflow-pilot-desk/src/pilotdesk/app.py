import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from . import cases, score

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
app = FastAPI(title="Workflow pilot desk")

Version = Literal["first", "team", "model"]
Threshold = Query(0.7, ge=0.0, le=1.0)


def _replay(key: str, version: str, threshold: float) -> dict:
    if key not in score.WORKFLOWS:
        raise HTTPException(404, "unknown workflow")
    if version == "model" and not os.environ.get("LLM_GATEWAY_URL"):
        raise HTTPException(409, "no language model is configured")
    return score.replay(key, version, threshold)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/portfolio")
def portfolio(version: Version = "first", threshold: float = Threshold) -> dict:
    flows = [_replay(key, version, threshold) for key in score.WORKFLOWS]
    for flow in flows:
        del flow["rows"]
    return {"workflows": flows, "model_available": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/api/workflows/{key}")
def workflow(key: str, version: Version = "first", threshold: float = Threshold) -> dict:
    return _replay(key, version, threshold)


@app.get("/api/workflows/{key}/rollout")
def rollout(key: str, version: Version = "first", threshold: float = Threshold) -> dict:
    result = _replay(key, version, threshold)
    if result["call"] != "Ship" or key not in cases.ROLLOUT:
        raise HTTPException(409, f"Only a workflow that passed the test rolls out. This one says: {result['call']}.")
    return score.rollout(key, result)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")
