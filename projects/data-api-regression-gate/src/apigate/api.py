from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import advise
from .changes import BY_ID, CHANGES, WORKLOAD
from .evaluate import evaluate
from .gate import Gate
from .stack import Stack

STATIC = Path(__file__).parent / "static"
state: dict = {}


@asynccontextmanager
async def lifespan(_: FastAPI):
    stack = Stack()
    stack.start()
    state["gate"] = Gate(stack)
    threading.Thread(target=_boot_eval, daemon=True).start()
    yield
    stack.stop()


def _boot_eval() -> None:
    state["eval"] = evaluate(state["gate"])


app = FastAPI(title="Data API regression gate", lifespan=lifespan)


class Run(BaseModel):
    change: str


def _change(change_id: str):
    if change_id not in BY_ID:
        raise HTTPException(404, "unknown change")
    return BY_ID[change_id]


@app.get("/health")
def health() -> dict:
    rest = state["gate"].stack.rest
    if rest is None or (rest.poll() is not None and not state["gate"].lock.locked()):
        raise HTTPException(503, "PostgREST is not running")
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/changes")
def changes() -> dict:
    return {
        "changes": [{"id": c.id, "title": c.title, "why": c.why, "sql": c.up} for c in CHANGES],
        "workload": [{"id": r.id, "caller": r.caller, "path": r.path} for r in WORKLOAD],
    }


@app.post("/api/gate")
def run_gate(body: Run) -> dict:
    return state["gate"].run(_change(body.change))


@app.post("/api/advise")
def run_advise(body: Run, request: Request) -> dict:
    """Ask the model, then prove or reject its fix on the real database."""
    change = _change(body.change)
    gate: Gate = state["gate"]
    before = gate.run(change)
    if before["verdict"] == "pass":
        return {"nothing_to_fix": True}
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    advice = advise.ask(change, before, visitor)
    refusal = advise.runnable(advice["fix"]) if advice["available"] else advice["reason"]
    proof = _prove(gate, change, advice["fix"]) if not refusal else None
    out = {"advice": advice, "refused": refusal, "proof": proof, "fallback": None}
    if not (proof and proof["passed"]):
        out["fallback"] = {"fix": change.rule_fix, **_prove(gate, change, change.rule_fix)}
    return out


def _prove(gate: Gate, change, fix: str) -> dict:
    result = gate.run(change, fix)
    return {"passed": result["verdict"] == "pass" and not result["fix_error"],
            "verdict": result["verdict"], "error": result["fix_error"],
            "findings": result["findings"]}


@app.get("/api/eval")
def eval_report() -> dict:
    return state.get("eval") or {"running": True}
