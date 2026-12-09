from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, evaluate, features, llm, model, platform, scenarios

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Attack-path model platform")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Asset(BaseModel):
    text: str = Field(min_length=3, max_length=300)


class Canary(BaseModel):
    candidate: str
    percent: int = Field(25, ge=5, le=100)


class Path_(BaseModel):
    version: str = "v2"
    values: dict[str, float]


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip() or "anon"


def entry(version: str) -> dict:
    m = platform.world()["registry"].get(version)
    if not m:
        raise HTTPException(404, "unknown model version")
    return m


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "model_configured": llm.configured()}


@app.post("/api/classify")
def classify(body: Asset, request: Request):
    return ai.classify(body.text, visitor(request))


@app.get("/api/schema")
def schema():
    return [f.__dict__ for f in features.SCHEMA]


@app.get("/api/registry")
def registry():
    return list(platform.world()["registry"].values())


@app.post("/api/canary")
def canary(body: Canary):
    entry(body.candidate)
    return platform.canary(body.candidate, body.percent)


@app.post("/api/score")
def score(body: Path_):
    m = entry(body.version)
    if set(body.values) - set(features.NAMES):
        raise HTTPException(422, "unknown feature")
    for f in features.SCHEMA:
        if f.name in body.values and not f.low <= body.values[f.name] <= f.high:
            raise HTTPException(422, f"{f.name} is outside {f.low} to {f.high}")
    missing = [n for n in m["features"] if n not in body.values]
    if missing:
        raise HTTPException(422, "missing features: " + ", ".join(missing))
    return {"score": round(model.predict(m["weights"], m["features"], body.values), 3),
            "version": m["version"], "artifact": m["artifact"]}


@app.get("/api/nightly/{name}")
def nightly(name: str):
    if name not in scenarios.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return {**platform.nightly(name), "changes": scenarios.CHANGE_LOG}


@app.post("/api/triage/{name}")
def triage(name: str, request: Request):
    if name not in scenarios.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return ai.triage(name, visitor(request))


@app.get("/api/eval")
def evaluation():
    return evaluate.run()
