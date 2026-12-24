from __future__ import annotations

import os
import secrets
import time
from collections import OrderedDict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import checks, codegen
from .draft import draft
from .engine import facts, rows_for
from .spec import Spec

app = FastAPI(title="Network Prototype Bench")
published: OrderedDict[str, Spec] = OrderedDict()
model_calls: deque[float] = deque()
MODEL_CALLS_PER_MINUTE = 20
KEEP = 200


class Need(BaseModel):
    need: str = Field(min_length=8, max_length=300)
    use_model: bool = True


class Example(BaseModel):
    id: str = Field(pattern=r"^CKT-\d{3}$")
    listed: bool
    why: str = Field(default="", max_length=90)


class Candidate(BaseModel):
    spec: Spec
    examples: list[Example] = Field(default=[], max_length=12)


def _run(c: Candidate) -> dict:
    examples = [e.model_dump() for e in c.examples]
    known = {f["id"] for f in facts()}
    if any(e["id"] not in known for e in examples):
        raise HTTPException(422, "Unknown circuit in the acceptance checks.")
    return {**checks.run(c.spec, examples), "columns": codegen.columns_for(c.spec),
            "files": codegen.files(c.spec, examples)}


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/start")
def start() -> dict:
    return {"samples": checks.SAMPLES, "circuits": [{"id": f["id"], "customer": f["customer"]} for f in facts()]}


@app.post("/api/draft")
def make_draft(body: Need, request: Request) -> dict:
    now = time.monotonic()
    while model_calls and now - model_calls[0] > 60:
        model_calls.popleft()
    use_model = body.use_model and len(model_calls) < MODEL_CALLS_PER_MINUTE
    if use_model:
        model_calls.append(now)
    out = draft(body.need, use_model, visitor=request.client.host if request.client else "")
    if body.use_model and not use_model:
        out["note"] = "The model is at its limit for this minute."
    if out["spec"] is None:
        raise HTTPException(422, "No filter found in that request. Name a limit, such as hours, ms, encryption "
                                 "or a conduit cut.")
    return out


@app.post("/api/evaluate")
def evaluate(body: Candidate) -> dict:
    return _run(body)


@app.post("/api/publish")
def publish(body: Candidate) -> dict:
    result = _run(body)
    if not result["ready"]:
        raise HTTPException(409, result["blocked_because"])
    key = secrets.token_hex(4)
    published[key] = body.spec
    while len(published) > KEEP:
        published.popitem(last=False)
    return {"url": f"/api/prototypes/{key}"}


@app.get("/api/prototypes/{key}")
def prototype(key: str) -> dict:
    spec = published.get(key)
    if spec is None:
        raise HTTPException(404, "That prototype is gone. They last until the app restarts.")
    return {"title": spec.title, "spec": spec.model_dump(), "rows": rows_for(spec)}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
