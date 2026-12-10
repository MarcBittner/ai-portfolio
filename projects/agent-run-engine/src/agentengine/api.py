from __future__ import annotations

import json
import os
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from . import bench, query
from .engine import TENANTS, Engine

STATIC = Path(__file__).parent / "static"
state: dict = {}
bench_lock = threading.Lock()


def connect():
    client = MongoClient(os.environ.get("MONGO_URL", "mongodb://127.0.0.1:27017"), serverSelectionTimeoutMS=2000)
    deadline = time.time() + 60
    while True:
        try:
            client.admin.command("ping")
            return client.agentengine
        except PyMongoError:
            if time.time() > deadline:
                raise
            time.sleep(0.5)


@asynccontextmanager
async def lifespan(app):
    if "engine" not in state:
        db = connect()
        for name in ("runs", "tickets"):
            db[name].drop()
        state["engine"] = Engine(db)
        state["engine"].start()
    yield


app = FastAPI(title="agent-run-engine", lifespan=lifespan)


class RunIn(BaseModel):
    question: str = Field(min_length=3, max_length=200)
    tenant: str = TENANTS[0]
    fault: str = Field("none", pattern="^(none|kill|pause)$")


class FilterIn(BaseModel):
    text: str = Field(max_length=500)


@app.get("/health")
def health():
    try:
        state["engine"].db.command("ping")
    except PyMongoError as exc:
        raise HTTPException(503, "database unavailable") from exc
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/runs")
def create_run(body: RunIn):
    engine = state["engine"]
    if body.tenant not in TENANTS:
        raise HTTPException(422, "unknown tenant")
    if engine.db.runs.count_documents({"status": {"$ne": "done"}}) >= 12:
        raise HTTPException(429, "the workers are busy, try again in a few seconds")
    stale = [r["_id"] for r in engine.db.runs.find({"status": "done"}, {"_id": 1}).sort("created_at", -1).skip(200)]
    if stale:
        engine.db.runs.delete_many({"_id": {"$in": stale}})
        engine.db.tickets.delete_many({"_id": {"$in": [f"{i}:act" for i in stale]}})
    return {"id": engine.submit(body.tenant, body.question, body.fault)}


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    run = state["engine"].view(run_id)
    if not run:
        raise HTTPException(404, "no such run")
    return run


@app.post("/api/validate")
def validate(body: FilterIn):
    try:
        return {"allowed": True, "plan": query.validate({"filter": json.loads(body.text)})}
    except query.Rejected as exc:
        return {"allowed": False, "reason": str(exc)}
    except ValueError:
        return {"allowed": False, "reason": "not valid JSON"}


def measured(fn):
    if not bench_lock.acquire(timeout=30):
        raise HTTPException(429, "another measurement is running")
    try:
        return fn(state["engine"].db)
    finally:
        bench_lock.release()


@app.post("/api/bench/race")
def bench_race():
    return measured(lambda db: {"results": [bench.race(db, atomic=False), bench.race(db, atomic=True)]})


@app.post("/api/bench/claim-cost")
def bench_cost():
    return measured(bench.claim_cost)


@app.post("/api/bench/fairness")
def bench_fairness():
    return measured(bench.fairness)
