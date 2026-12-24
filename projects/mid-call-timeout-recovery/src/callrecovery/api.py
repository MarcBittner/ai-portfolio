import itertools
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import engine, speech

app = FastAPI(title="Mid-call timeout recovery")
STATIC = Path(__file__).parent / "static"
MAX_CALLS = 200
calls: dict[int, engine.Call] = {}
ids = itertools.count(1)
lock = threading.Lock()


class Run(BaseModel):
    policy: Literal["retry", "check", "keyed"]
    fault: Literal["none", "lost_reply", "never_arrived", "late_commit", "outage"]
    fault_step: Literal["create_return_label", "issue_refund", "send_confirmation_text"]


class Reconcile(BaseModel):
    order_system_up: bool


def view(call_id: int, call: engine.Call) -> dict:
    verdict = call.verdict()
    return {"id": call_id, "policy": call.policy, "events": call.events, "verdict": verdict,
            "pending": call.pending, "longest_silence": call.longest_silence(),
            "ledger": {s: call.system.count(s) for s in engine.WRITE_STEPS},
            "line_source": call.line_source, "line_note": call.line_note}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/calls")
def place(run: Run):
    call = engine.run_call(run.policy, run.fault, run.fault_step, speech.refund_line)
    with lock:
        call_id = next(ids)
        calls[call_id] = call
        while len(calls) > MAX_CALLS:
            del calls[next(iter(calls))]
    return view(call_id, call)


@app.post("/api/calls/{call_id}/reconcile")
def reconcile(call_id: int, body: Reconcile):
    with lock:
        call = calls.get(call_id)
        if not call:
            raise HTTPException(404, "That call is gone. Replay it.")
        if not call.pending:
            raise HTTPException(409, "Nothing on this call is waiting for a person.")
        try:
            engine.reconcile(call, body.order_system_up)
        except engine.StillDown:
            raise HTTPException(424, "The order system still does not answer. The call stays in the queue.") from None
        return view(call_id, call)


@app.get("/api/check")
def check():
    return {"rules": engine.release_check()}


@app.post("/api/reset")
def reset():
    with lock:
        calls.clear()
    return {"status": "reset"}


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
