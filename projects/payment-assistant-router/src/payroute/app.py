import os
import threading
import time
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .data import ACCOUNT, SAMPLES
from .evals import compare, gate
from .router import Policy, decide, find_order

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
TOOL_ATTEMPTS = 3

app = FastAPI(title="Payment assistant router")
lock = threading.Lock()
state: dict = {}


def reset() -> None:
    state.clear()
    state.update(history=[Policy()], pending={}, done={}, ledger=[], next_id=0)


reset()


class Message(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class Confirm(BaseModel):
    request_id: str
    payment_system: Literal["ok", "times_out"] = "ok"


class Candidate(BaseModel):
    version: Literal["v1", "v2", "v3"]
    threshold: float = Field(ge=0.0, le=0.95)


def live() -> Policy:
    return state["history"][-1]


def overview() -> dict:
    return {"live": asdict(live()), "can_roll_back": len(state["history"]) > 1, "account": ACCOUNT,
            "samples": SAMPLES, "ledger": state["ledger"]}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/state")
def get_state():
    return overview()


@app.post("/api/reset")
def post_reset():
    with lock:
        reset()
    return overview()


@app.post("/api/route")
def route(body: Message):
    result = decide(body.message, live())
    with lock:
        if result["needs_confirmation"]:
            state["next_id"] += 1
            request_id = f"req-{state['next_id']}"
            state["pending"][request_id] = (result["intent"], find_order(result["message"]))
            while len(state["pending"]) > 200:
                state["pending"].pop(next(iter(state["pending"])))
            result["request_id"] = request_id
    return result


@app.post("/api/confirm")
def confirm(body: Confirm):
    with lock:
        if body.request_id in state["done"]:
            return {"status": "duplicate", "detail": "Already done. The same request is not run twice.",
                    "ledger": state["ledger"]}
        if body.request_id not in state["pending"]:
            raise HTTPException(404, "Unknown request. Send the message again.")
        if body.payment_system == "times_out":
            log = [f"Attempt {n}: payment system timed out." for n in range(1, TOOL_ATTEMPTS + 1)]
            log.append("Handed to a person. The account is unchanged and the request can be retried.")
            return JSONResponse({"status": "failed", "detail": " ".join(log), "ledger": state["ledger"]}, 424)
        intent, order = state["pending"][body.request_id]
        what = "Due date moved by 7 days" if intent == "change_payment" else f"Charged ${order['amount']:.2f}"
        entry = {"request_id": body.request_id, "order": order["id"], "what": what, "at": time.strftime("%H:%M:%S", time.gmtime())}
        state["ledger"] = (state["ledger"] + [entry])[-20:]
        state["done"][body.request_id] = entry
        return {"status": "done", "detail": f"{what} on order {order['id']}.", "ledger": state["ledger"]}


@app.get("/api/compare")
def get_compare():
    return compare(live())


@app.post("/api/gate")
def post_gate(body: Candidate):
    return gate(live(), Policy(body.version, body.threshold))


@app.post("/api/promote")
def promote(body: Candidate):
    candidate = Policy(body.version, body.threshold)
    with lock:
        report = gate(live(), candidate)
        if not report["passed"]:
            raise HTTPException(409, "The release gate blocks this candidate. " + " ".join(report["reasons"]))
        state["history"] = (state["history"] + [candidate])[-10:]
    return overview()


@app.post("/api/rollback")
def rollback():
    with lock:
        if len(state["history"]) < 2:
            raise HTTPException(409, "Nothing to roll back to.")
        state["history"].pop()
    return overview()
