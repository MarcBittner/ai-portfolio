from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evals, extract, llm, redact, samples, transcript
from .store import Store
from .telemetry import Telemetry

app = FastAPI(title="Meeting context API", version="1", description="Transcript in; decisions and action items out, each with the line that proves it.")
STATIC = Path(__file__).parent / "static"
store = Store()
telemetry = Telemetry()
log = logging.getLogger("uvicorn.error")

Workspace = Header(alias="x-workspace-key", min_length=16, max_length=128, description="Any random string of 16+ characters. Records are visible only with the same key.")


class Upload(BaseModel):
    transcript: str = Field(min_length=1, max_length=12000, description="One turn per line: `Name: what they said`, optional leading timestamp.")
    title: str = Field(default="Untitled conversation", max_length=120)
    redact_names: bool = False
    use_model: bool = True


class StatusBody(BaseModel):
    status: Literal["open", "done"]


@app.middleware("http")
async def observe(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    route = getattr(request.scope.get("route"), "path", "unmatched")
    ms = (time.perf_counter() - start) * 1000
    if route != "/health":
        telemetry.request(f"{request.method} {route}", response.status_code, ms)
        log.info(json.dumps({"route": route, "method": request.method, "status": response.status_code, "ms": round(ms, 1)}))
    response.headers["x-content-type-options"] = "nosniff"
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model_configured": llm.enabled()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def sample_list() -> list:
    return samples.SAMPLES


@app.post("/v1/transcripts", status_code=201)
def create(body: Upload, request: Request, key: str = Workspace) -> dict:
    lines = transcript.parse(body.transcript)
    if not lines:
        raise HTTPException(422, "no transcript lines found")
    if len(lines) > 300:
        raise HTTPException(413, "at most 300 lines")
    masked = 0
    title = body.title
    if body.redact_names:
        title = redact.scrub(title, redact.aliases(lines))
        lines, masked = redact.apply(lines)
    digest = hashlib.sha256(json.dumps([[x.speaker, x.text] for x in lines] + [body.redact_names, body.use_model]).encode()).hexdigest()
    if existing := store.find(key, digest):
        return {**store.get(key, existing), "duplicate": True, "rejected": [], "open_questions": [], "model_saw": None}
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "")
    result = extract.run(lines, body.use_model, visitor=visitor)
    telemetry.sources[result["source"]] += 1
    telemetry.rejected += len(result["rejected"])
    tid = store.save(key, digest, title, body.redact_names, masked, result["source"], lines, result["items"])
    return {**store.get(key, tid), "duplicate": False, "rejected": result["rejected"], "open_questions": result["open_questions"], "model_saw": result["model_saw"]}


@app.get("/v1/transcripts/{transcript_id}")
def read(transcript_id: str, key: str = Workspace) -> dict:
    if not (found := store.get(key, transcript_id)):
        raise HTTPException(404, "not found in this workspace")
    return found


@app.get("/v1/action-items")
def action_items(key: str = Workspace, owner: str | None = None, status: Literal["open", "done"] | None = None) -> list:
    return store.actions(key, owner, status)


@app.patch("/v1/action-items/{item_id}")
def update_item(item_id: int, body: StatusBody, key: str = Workspace) -> dict:
    if not store.set_status(key, item_id, body.status):
        raise HTTPException(404, "not found in this workspace")
    return {"id": item_id, "status": body.status}


@app.get("/api/eval")
def eval_report() -> dict:
    return evals.report()


@app.get("/api/metrics")
def metrics() -> dict:
    return telemetry.report()
