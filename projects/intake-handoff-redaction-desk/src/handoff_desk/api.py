from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, evals, llm, pipeline, scheduler, usage

app = FastAPI(title="Intake handoff redaction desk")
STATIC = Path(__file__).parent / "static"
stats = usage.Usage()
api = scheduler.FlakyScheduler()
runs: OrderedDict[str, tuple[str, dict]] = OrderedDict()


class RunBody(BaseModel):
    note: str = Field(min_length=1, max_length=2000)
    use_model: bool = True


class ApproveBody(BaseModel):
    run_id: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model_configured": llm.enabled()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples() -> list:
    return data.SAMPLES


@app.post("/api/run")
def run(body: RunBody, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "")
    result = pipeline.run(body.note, body.use_model, visitor=visitor)
    stats.runs += 1
    stats.blocked += bool(result["blocked"])
    stats.tokens += result["tokens_est"]
    run_id = f"R{stats.runs}"
    runs[run_id] = (body.note, result)
    while len(runs) > 500:
        runs.popitem(last=False)
    return {"run_id": run_id, **result}


@app.post("/api/approve")
def approve(body: ApproveBody) -> dict:
    if body.run_id not in runs:
        raise HTTPException(404, "unknown run; run the note again")
    note, result = runs[body.run_id]
    if result["blocked"]:
        raise HTTPException(409, "blocked by the gate: " + "; ".join(result["blocked"]))
    key = scheduler.idempotency_key(note, result["ticket"])
    repeat = key in api.records
    sent = scheduler.send(api, key, result["ticket"])
    if sent["ok"] and not repeat:
        stats.sent += 1
    return {**sent, "already_sent": repeat}


@app.get("/api/eval")
def eval_report() -> dict:
    return evals.report()


@app.get("/api/usage")
def usage_report() -> dict:
    return stats.report()
