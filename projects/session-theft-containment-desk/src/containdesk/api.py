import threading
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai
from .desk import Desk, Refused
from .evidence import ACCOUNT, EVENTS, INCIDENT, footholds, suspicious_sessions

app = FastAPI(title="Session theft containment desk")
lock = threading.Lock()
desk = Desk()


class Approval(BaseModel):
    actions: list[str] = Field(max_length=10)
    digest: str = Field(max_length=64)


def view():
    hit = suspicious_sessions(EVENTS)[0]
    return {"incident": INCIDENT, "account": ACCOUNT, "stage": desk.stage, "events": EVENTS,
            "sightings": [hit["first"], hit["second"]],
            "quiet": [e for e in EVENTS if e["account"] != ACCOUNT],
            "plan": [h | {"approved": h["id"] in desk.approved, "status": desk.status.get(h["id"])}
                     for h in desk.plan()],
            "digest": desk.digest() if desk.held else None,
            "summary": desk.summary, "audit": desk.audit, "report": desk.report}


def reply(code=200, message=""):
    return JSONResponse(view() | {"message": message}, status_code=code)


@app.exception_handler(Refused)
def refused(_, exc):
    with lock:
        return reply(409, str(exc))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state():
    with lock:
        return reply()


@app.post("/api/reset")
def reset():
    global desk
    with lock:
        desk = Desk()
        return reply(message="Sample data reset.")


@app.post("/api/investigate")
def investigate():
    with lock:
        desk.need("new")
    # Outside the lock: a slow model must not freeze the page for other visitors.
    summary = ai.summarise(EVENTS, footholds(EVENTS))
    with lock:
        desk.investigate(summary)
        return reply(message=f"Found {len(desk.held)} things the attacker still holds.")


@app.post("/api/approve")
def approve(body: Approval):
    with lock:
        desk.approve(body.actions, body.digest)
        return reply(message=f"Approved {len(desk.approved)} of {len(desk.held)} actions. Nothing has run yet.")


@app.post("/api/run")
def run():
    with lock:
        lost = desk.run()
        if not lost:
            return reply(message="All accepted. Accepted is not confirmed: check the live state.")
        systems = ", ".join(h["system"] for h in desk.held if h["id"] in lost)
        return reply(424, f"{systems} did not answer in time. That step may or may not have happened.")


@app.post("/api/check")
def check():
    with lock:
        unconfirmed = desk.check_and_retry()
        if unconfirmed:
            return reply(424, "Some approved steps are still not confirmed. They stay open.")
        left = len(desk.held) - len(desk.approved)
        return reply(message=f"{left} items were not approved and stay open." if left else
                     "Every item is confirmed gone by reading the live systems.")


@app.post("/api/close")
def close():
    with lock:
        desk.close()
        return reply(message="Incident closed. The write-up is below.")


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
