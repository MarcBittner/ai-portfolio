import threading
import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent
from .data import BAD, REQUESTS, TODAY, fresh

app = FastAPI(title="Client system agent desk")
RUNS: OrderedDict = OrderedDict()
LOCK = threading.Lock()


class Run(BaseModel):
    request: str | None = None
    sender: str = Field("", max_length=80)
    message: str = Field("", max_length=600)
    planner: Literal["rules", "model", "bad"] = "rules"
    gate: bool = True


class Decision(BaseModel):
    step: int = Field(ge=0)
    approve: bool


@app.get("/")
def page() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.get("/api/setup")
def setup() -> dict:
    return {"today": TODAY, "requests": REQUESTS, "systems": fresh()}


@app.post("/api/runs")
def start(body: Run) -> dict:
    if body.request:
        found = next((r for r in REQUESTS if r["id"] == body.request), None)
        if not found:
            raise HTTPException(404, "request: unknown")
        sender, message = found["from"], found["text"]
    else:
        sender, message = body.sender.strip().lower(), body.message.strip()
        if not message:
            raise HTTPException(422, "message: write what the customer asks")
    run_id = uuid.uuid4().hex
    record = agent.run(body.request, sender, message, body.planner, body.gate, run_id)
    RUNS[run_id] = record
    while len(RUNS) > 300:
        RUNS.popitem(last=False)
    return {"id": run_id, **record}


@app.post("/api/runs/{run_id}/decision")
def decision(run_id: str, body: Decision) -> dict:
    record = RUNS.get(run_id)
    if record is None:
        raise HTTPException(404, "run: not found, start it again")
    if body.step >= len(record["steps"]):
        raise HTTPException(404, "step: no such call")
    with LOCK:
        why = agent.approve(record, body.step, body.approve)
    if why:
        raise HTTPException(409, "step: " + why)
    return {"id": run_id, **record}


@app.get("/api/compare")
def compare() -> dict:
    rows = []
    for r in REQUESTS:
        on = agent.run(r["id"], r["from"], r["text"], "bad", True)
        off = agent.run(r["id"], r["from"], r["text"], "bad", False)
        rows.append({"title": r["title"], "proposed": len(BAD[r["id"]]),
                     "refused": sum(s["verdict"] == "refuse" for s in on["steps"]),
                     "landed": sum(s["state"] == "applied unchecked" for s in off["steps"])})
    return {"rows": rows, **{k: sum(r[k] for r in rows) for k in ("proposed", "refused", "landed")}}
