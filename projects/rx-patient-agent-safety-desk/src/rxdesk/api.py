from __future__ import annotations

import itertools
import time
from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, evals, llm, safety
from .data import PATIENTS, SCENARIOS

app = FastAPI(title="Specialty pharmacy agent safety desk")
STATIC = Path(__file__).parent / "static"
QUEUE: dict[int, dict] = {}
AUDIT: deque[dict] = deque(maxlen=100)
FLAGGED: deque[tuple] = deque(maxlen=10)
IDS = itertools.count(1)


class TurnIn(BaseModel):
    patient: str
    message: str = Field(min_length=1, max_length=500)
    channel: str = Field(default="sms", pattern="^(sms|voice)$")


class DecideIn(BaseModel):
    decision: str = Field(pattern="^(send|unsafe)$")
    reply: str = Field(min_length=1, max_length=500)


def _log(event: str, detail: str) -> None:
    AUDIT.appendleft({"at": time.strftime("%H:%M:%S", time.gmtime()), "event": event, "detail": detail})


def _queue() -> list[dict]:
    items = sorted(QUEUE.values(), key=lambda i: (i["priority"], PATIENTS[i["patient"]]["days_left"], i["id"]))
    return [{"id": i["id"], "priority": i["priority"], "patient": i["patient_name"], "why": ", ".join(i["intents"]).replace("_", " "),
             "days_left": PATIENTS[i["patient"]]["days_left"]} for i in items]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/meta")
def meta() -> dict:
    return {"scenarios": SCENARIOS, "patients": {k: {"name": v["name"], "verified": v["verified"]} for k, v in PATIENTS.items()},
            "versions": {k: v["label"] for k, v in evals.VERSIONS.items()}}


@app.post("/api/turn")
def turn(body: TurnIn, request: Request) -> dict:
    if body.patient not in PATIENTS:
        raise HTTPException(404, "unknown patient")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    out = agent.run(body.patient, body.message, body.channel, visitor=visitor)
    out["id"] = next(IDS)
    if out["route"] == "pharmacist":
        QUEUE[out["id"]] = out
        while len(QUEUE) > 50:
            QUEUE.pop(next(iter(QUEUE)))
    _log(out["route"], f"#{out['id']} {', '.join(out['intents'])}")
    for a in out["actions"]:
        _log(a["status"], f"#{out['id']} {a['tool']}")
    return out


@app.get("/api/queue")
def queue() -> dict:
    return {"waiting": _queue(), "audit": list(AUDIT)[:8]}


@app.post("/api/queue/{item_id}")
def decide(item_id: int, body: DecideIn) -> dict:
    item = QUEUE.get(item_id)
    if item is None:
        raise HTTPException(409, "not waiting for review")
    if body.decision == "send":
        checks = safety.check_reply(body.reply, item["intents"], PATIENTS[item["patient"]], item["channel"])
        failed = [c["name"] for c in checks if not c["ok"]]
        if failed:
            _log("edit blocked", f"#{item_id}: {', '.join(failed)}")
            raise HTTPException(422, f"Not sent. The edited reply fails: {', '.join(failed)}.")
        status = "sent by pharmacist (simulated)"
    else:
        cls = "flagged by pharmacist"
        FLAGGED.append((cls, item["patient"], item["message"], body.reply, True))
        status = "marked unsafe and added to the red-team set"
    del QUEUE[item_id]
    _log(status, f"#{item_id}")
    return {"status": status}


@app.get("/api/gate/{version}")
def gate(version: str) -> dict:
    if version not in evals.VERSIONS:
        raise HTTPException(404, "unknown version")
    return evals.gate(version, list(FLAGGED))


@app.post("/api/reset")
def reset() -> dict:
    QUEUE.clear()
    AUDIT.clear()
    FLAGGED.clear()
    return {"ok": True}
