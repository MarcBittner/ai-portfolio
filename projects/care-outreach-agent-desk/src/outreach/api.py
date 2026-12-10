from __future__ import annotations

import itertools
import time
from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, evals, llm, safety
from .data import MEMBERS, SCENARIOS

app = FastAPI(title="Care outreach agent desk")
STATIC = Path(__file__).parent / "static"
QUEUE: dict[int, dict] = {}
AUDIT: deque[dict] = deque(maxlen=200)
FLAGGED: deque[str] = deque(maxlen=10)
COUNTS = {"messages": 0, "waited_for_person": 0, "sent_by_agent": 0, "model_drafts_rejected": 0}
IDS = itertools.count(1)


class RunIn(BaseModel):
    member: str
    message: str = Field(min_length=1, max_length=500)
    autonomy: str = "draft"


class DecideIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    reply: str = Field(min_length=1, max_length=500)


def _log(event: str, detail: str) -> None:
    AUDIT.appendleft({"at": time.strftime("%H:%M:%S", time.gmtime()), "event": event, "detail": detail})


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/meta")
def meta() -> dict:
    return {"members": MEMBERS, "scenarios": SCENARIOS, "autonomy": agent.AUTONOMY,
            "versions": {k: {"label": v["label"], "change": v["change"]} for k, v in evals.VERSIONS.items()}}


@app.post("/api/run")
def run(body: RunIn, request: Request) -> dict:
    if body.member not in MEMBERS or body.autonomy not in agent.AUTONOMY:
        raise HTTPException(404, "unknown member or autonomy level")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    out = agent.run(body.member, body.message, body.autonomy, visitor)
    out["id"] = next(IDS)
    waiting = out["reply_status"] == "waiting for approval"
    COUNTS["messages"] += 1
    COUNTS["waited_for_person" if waiting else "sent_by_agent"] += 1
    COUNTS["model_drafts_rejected"] += bool(out["rejected_model_text"])
    if waiting:
        QUEUE[out["id"]] = out
        while len(QUEUE) > 100:
            QUEUE.pop(next(iter(QUEUE)))
    _log("message", f"#{out['id']} {', '.join(out['intents'])}: reply {out['reply_status']}")
    for a in out["actions"]:
        _log(a["status"], f"#{out['id']} {a['tool']}")
    return out


@app.post("/api/messages/{message_id}/decide")
def decide(message_id: int, body: DecideIn) -> dict:
    item = QUEUE.get(message_id)
    if item is None:
        raise HTTPException(409, "not waiting for review (already decided or sent)")
    if body.decision == "approve":
        checks = safety.check_reply(body.reply, item["intents"], MEMBERS[item["member"]]["verified_sender"])
        failed = [c["name"] for c in checks if not c["ok"]]
        if failed:
            _log("edit blocked", f"#{message_id}: {', '.join(failed)}")
            raise HTTPException(422, f"Not sent. The edited reply fails: {', '.join(failed)}.")
        status = "approved and sent (simulated)"
    else:
        FLAGGED.append(body.reply)
        status = "rejected: reply added to the eval set"
    del QUEUE[message_id]
    _log(status, f"#{message_id}")
    return {"status": status}


@app.get("/api/gate/{version}")
def gate(version: str) -> dict:
    if version not in evals.VERSIONS:
        raise HTTPException(404, "unknown version")
    return evals.gate(version, list(FLAGGED))


@app.get("/api/ops")
def ops() -> dict:
    return {**COUNTS, "waiting_now": len(QUEUE), "audit": list(AUDIT)[:10]}


@app.post("/api/reset")
def reset() -> dict:
    QUEUE.clear()
    AUDIT.clear()
    FLAGGED.clear()
    COUNTS.update(dict.fromkeys(COUNTS, 0))
    return {"ok": True}
