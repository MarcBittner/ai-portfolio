from __future__ import annotations

import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from . import ask as asker
from . import dataset, evaluate, llm, models, pipeline
from .store import ResultStore

app = FastAPI(title="vision-batch-inference-desk")
STATIC = Path(__file__).parent / "static"
JOBS: OrderedDict[str, ResultStore] = OrderedDict()
LOCK = threading.Lock()
MAX_JOBS = 20


def store_for(job: str) -> ResultStore:
    if job not in JOBS:
        JOBS[job] = ResultStore()
        while len(JOBS) > MAX_JOBS:
            JOBS.popitem(last=False)
    JOBS.move_to_end(job)
    return JOBS[job]


def known(model: str) -> str:
    if model not in models.REGISTRY:
        raise HTTPException(404, f"unknown model {model!r}")
    return model


class RunIn(BaseModel):
    job: str = Field("default", max_length=40)
    model: str = "detector-large"
    workers: int = Field(4, ge=1, le=8)
    batch_size: int = Field(16, ge=1, le=64)
    prefetch: int = Field(8, ge=1, le=16)
    faults: bool = True
    checkpoint: bool = True


class AskIn(BaseModel):
    job: str = Field("default", max_length=40)
    model: str = "detector-large"
    question: str = Field(min_length=3, max_length=200)


class PlanIn(BaseModel):
    model: str = "detector-large"
    deadline_s: float = Field(240, gt=0, le=36000)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "models": len(models.REGISTRY), "frames": dataset.SIZE, "llm": llm.enabled()}


@app.get("/api/models")
def list_models() -> list[dict]:
    return models.describe()


@app.post("/api/run")
def run(body: RunIn) -> dict:
    cfg = pipeline.Config(**body.model_dump(exclude={"job"}) | {"model": known(body.model)})
    with LOCK:
        return pipeline.run(cfg, store_for(body.job))


@app.post("/api/ask")
def ask(body: AskIn, request: Request) -> dict:
    model = models.REGISTRY[known(body.model)]
    if model.spec.task != "detection":
        raise HTTPException(422, "ask works on detector results")
    answer = asker.ask(body.question, request.client.host if request.client else "")
    query = asker.to_filter(answer["view"], model.spec.key)
    with LOCK:
        store = store_for(body.job)
        if not store.index["model"].get(model.spec.key):
            pipeline.run(pipeline.Config(model=body.model, faults=False), store)
        found = store.find(query)
    for doc in found["docs"]:
        doc["truth"] = [[b.label, b.x, b.y, b.w, b.h] for b in dataset.sample(doc["sample_id"]).truth]
    return answer | {"filter": query, "result": found}


@app.post("/api/plan")
def plan(body: PlanIn) -> dict:
    return pipeline.plan(known(body.model), body.deadline_s)


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.evaluate()


@app.get("/api/frame/{frame_id}.bmp")
def frame(frame_id: int) -> Response:
    if not 0 <= frame_id < dataset.SIZE:
        raise HTTPException(404, "no such frame")
    return Response(dataset.bmp(frame_id), media_type="image/bmp", headers={"cache-control": "max-age=86400"})
