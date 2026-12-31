from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine
from .data import CANDIDATES, KEYS

app = FastAPI(title="Release sign-off desk", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"
Name = Literal["robot", "fleet", "agent"]


class Plan(BaseModel):
    installer: Literal["ab", "in_place"] = "ab"
    health_check: bool = True
    halt_on_failure: bool = True
    fault: Literal["none", "power_cut", "bad_release"] = "power_cut"


class Waiver(BaseModel):
    finding: str = Field(max_length=200)
    owner: str = Field(max_length=80)
    reason: str = Field(max_length=500)
    expires: dt.date


class Decision(BaseModel):
    candidate: Name
    decision: Literal["approve", "reject"]
    reviewer: str = Field(min_length=1, max_length=80)
    reason: str = Field(min_length=1, max_length=1000)
    exceptions: list[Waiver] = Field(default=[], max_length=30)
    plan: Plan
    chain: list[dict] = Field(default=[], max_length=50)


class Chain(BaseModel):
    chain: list[dict] = Field(max_length=51)


class Diff(BaseModel):
    diff: str = Field(max_length=200_000)


def known(name: str) -> str:
    if name not in CANDIDATES:
        raise HTTPException(404, "No such release candidate.")
    return name


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/candidates")
def candidates():
    return {"candidates": [{"id": k, "name": v["name"], "version": v["version"]} for k, v in CANDIDATES.items()],
            "keys": KEYS}


@app.get("/api/review/{name}")
def review(name: str):
    return engine.review(known(name))


@app.get("/api/sbom/{name}")
def sbom(name: str):
    return engine.sbom(known(name))


@app.post("/api/rehearse")
def rehearse(plan: Plan):
    return engine.rehearse(plan.model_dump())


@app.post("/api/classify")
def classify(body: Diff):
    return {"hits": engine.classify(body.diff)}


@app.post("/api/decide")
def decide(d: Decision):
    try:
        record = engine.decide(d.candidate, d.decision, d.reviewer, d.reason, [e.model_dump() for e in d.exceptions],
                               d.plan.model_dump(), d.chain, dt.datetime.now(dt.UTC))
    except ValueError as e:
        raise HTTPException(409, str(e)) from None
    return {"record": record}


@app.post("/api/verify")
def verify(body: Chain):
    return engine.verify(body.chain)
