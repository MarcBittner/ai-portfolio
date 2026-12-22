import json
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from golive import audit, data, engine, evals, readers


def warm() -> None:
    """The shared small model takes seconds per note; read the known notes before the first visitor asks."""
    for c in data.EVALS + data.QUEUE:
        readers.read(c["note"], {"read_note": "model"})


@asynccontextmanager
async def lifespan(_: FastAPI):
    if os.environ.get("WARM_MODEL"):
        threading.Thread(target=warm, daemon=True).start()
    yield


app = FastAPI(title="Invoice exception go-live", lifespan=lifespan)
STATIC = Path(__file__).parent / "static"
lock = threading.Lock()


def fresh() -> dict:
    return {"config": {"read_note": "model"}, "eval": None, "live": False, "runs": {}, "trail": []}


state = fresh()


class Config(BaseModel):
    read_note: Literal["model", "keywords"]


class Review(BaseModel):
    reviewer: str = Field(min_length=2, max_length=40)
    approve: bool


def find(cid: str) -> dict:
    for c in data.QUEUE:
        if c["id"] == cid:
            return c
    raise HTTPException(404, "no such invoice")


def view() -> dict:
    events = [e["event"] for e in state["trail"]]
    return {
        "config": state["config"], "eval": state["eval"], "live": state["live"], "trail": state["trail"],
        "auto_limit_cents": data.AUTO_LIMIT_CENTS,
        "queue": [{**c, "run": state["runs"].get(c["id"])} for c in data.QUEUE],
        "month": {
            "Cleared automatically": events.count("cleared automatically"),
            "Sent to a person": events.count("sent to a person"),
            "Approved by a person": events.count("approved"),
            "Rejected by a person": events.count("rejected"),
            "Model failures": events.count("model failed"),
        },
    }


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def get_state():
    return view()


@app.put("/api/config")
def set_config(config: Config):
    with lock:
        if config.read_note != state["config"]["read_note"]:
            state.update(config=config.model_dump(), eval=None, live=False, runs={})
            audit.append(state["trail"], "engineer", "model changed",
                         f"{json.dumps(state['config'])}; launch approval withdrawn")
    return view()


@app.post("/api/eval")
def run_eval():
    config = dict(state["config"])
    result = evals.run(config)
    with lock:
        if config != state["config"]:
            raise HTTPException(409, "the model changed while the tests ran; run them again")
        state["eval"] = result
        if not result["passed"]:
            state["live"] = False
        summary = ", ".join(f"{m['key']} {m['value']}" for m in result["metrics"])
        audit.append(state["trail"], "engineer", "tests passed" if result["passed"] else "tests failed", summary)
    return view()


@app.post("/api/launch")
def launch():
    with lock:
        if not (state["eval"] and state["eval"]["passed"]):
            raise HTTPException(409, "launch is blocked until the tests pass on the current model")
        state["live"] = True
        state["runs"] = {}
        audit.append(state["trail"], "engineer", "launched", json.dumps(state["config"]))
    return view()


@app.post("/api/invoices/{cid}/run")
def run_invoice(cid: str):
    c = find(cid)
    config = dict(state["config"])
    result = engine.run(c, config)
    with lock:
        if config != state["config"]:
            raise HTTPException(409, "the model changed; run the invoice again")
        if cid in state["runs"]:
            return view()
        if result["reader"]["failed"]:
            audit.append(state["trail"], "agent", "model failed", f"{cid}: {result['reader']['failed']}")
        summary = (f"{cid}: {result['action']} {engine.money(result['pay_cents'])} under {result['clause']['id']}, "
                   f"read by {result['reader']['by']}")
        if not state["live"]:
            status, event = "shadow", "proposed only (not launched)"
        elif result["needs_person"]:
            status, event = "waiting", "sent to a person"
        else:
            status, event = "cleared", "cleared automatically"
        audit.append(state["trail"], "agent", event, summary)
        state["runs"][cid] = {**result, "status": status}
    return view()


@app.post("/api/invoices/{cid}/review")
def review(cid: str, body: Review):
    find(cid)
    with lock:
        run = state["runs"].get(cid)
        if not run or run["status"] != "waiting":
            raise HTTPException(409, "this invoice is not waiting for a person")
        run["status"] = "approved" if body.approve else "rejected"
        audit.append(state["trail"], body.reviewer.strip(), run["status"],
                     f"{cid}: {run['action']} {engine.money(run['pay_cents'])}")
    return view()


@app.get("/api/audit/verify")
def verify():
    broken = audit.verify(state["trail"])
    return {"ok": broken == 0, "broken_at": broken, "entries": len(state["trail"])}


@app.post("/api/reset")
def reset():
    with lock:
        state.clear()
        state.update(fresh())
    return view()
