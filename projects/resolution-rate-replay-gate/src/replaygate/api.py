import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import agent, gate, reply
from .data import AUTO_LIMIT_CENTS, POLICY_DAYS, TARGET_PCT, TEMPLATE_DAYS, TICKETS

app = FastAPI(title="Resolution rate replay gate")
STATIC = Path(__file__).parent / "static"
lock = threading.Lock()
live = {"version": 1, "settings": agent.Settings()}


class Publish(BaseModel):
    settings: agent.Settings
    based_on: int


# async, so a slow model that holds the worker threads cannot make the container look dead
@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/state")
def state() -> dict:
    with lock:
        version, settings = live["version"], live["settings"]
    return {"version": version, "settings": settings, "target_pct": TARGET_PCT, "policy_days": POLICY_DAYS,
            "template_days": TEMPLATE_DAYS, "limit_cents": AUTO_LIMIT_CENTS, **gate.judge(settings, settings)}


@app.post("/api/replay")
def replay(settings: agent.Settings) -> dict:
    with lock:
        version, current = live["version"], live["settings"]
    return {"version": version, **gate.judge(settings, current)}


@app.post("/api/publish")
def publish(body: Publish) -> dict:
    with lock:
        verdict = gate.judge(body.settings, live["settings"])
        if verdict["ready"] and verdict["is_live"]:
            return {"version": live["version"], "changed": False}
        if body.based_on != live["version"]:
            reason = (f"The live agent was changed or reset since this page loaded. It is now version {live['version']}. "
                      "The results are now compared with that version. Press Go live again to use your change")
            raise HTTPException(409, {"reasons": [reason]})
        if not verdict["ready"]:
            raise HTTPException(409, {"reasons": verdict["reasons"]})
        live.update(version=live["version"] + 1, settings=body.settings)
        return {"version": live["version"], "changed": True}


@app.post("/api/tickets/{ticket_id}/reply")
def customer_reply(ticket_id: str, settings: agent.Settings, request: Request) -> dict:
    ticket = next((t for t in TICKETS if t.id == ticket_id), None)
    if not ticket:
        raise HTTPException(404, "No such ticket")
    result = gate.replay_one(ticket, settings)
    if not result["correct"]:
        raise HTTPException(409, "No reply is drafted for a ticket the agent gets wrong")
    return reply.draft(result, request.headers.get("x-forwarded-for", "").split(",")[0])


@app.post("/api/reset")
def reset() -> dict:
    with lock:
        live.update(version=1, settings=agent.Settings())
    return {"status": "reset"}


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
