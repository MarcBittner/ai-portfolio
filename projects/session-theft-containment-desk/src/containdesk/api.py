import threading
from collections import OrderedDict
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai
from .desk import Desk, Refused
from .evidence import ACCOUNT, EVENTS, INCIDENT, footholds, suspicious_sessions

app = FastAPI(title="Session theft containment desk")
lock = threading.Lock()
# One desk for each browser tab, so visitors do not press each other's buttons. The oldest is dropped.
MAX_DESKS = 300
desks: OrderedDict[str, Desk] = OrderedDict()
Visit = Annotated[str, Header(max_length=64)]


def at(visit):
    desk = desks[visit] = desks.get(visit) or Desk()
    desks.move_to_end(visit)
    while len(desks) > MAX_DESKS:
        desks.popitem(last=False)
    return desk


class Approval(BaseModel):
    actions: list[str] = Field(max_length=10)
    digest: str = Field(max_length=64)


def view(desk):
    hit = suspicious_sessions(EVENTS)[0]
    return {"incident": INCIDENT, "account": ACCOUNT, "stage": desk.stage, "events": EVENTS,
            "sightings": [hit["first"], hit["second"]],
            "quiet": [e for e in EVENTS if e["account"] != ACCOUNT],
            "plan": [h | {"approved": h["id"] in desk.approved, "sent": h["id"] in desk.sent, "status": desk.status.get(h["id"])}
                     for h in desk.plan()],
            "digest": desk.digest() if desk.held else None,
            "summary": desk.summary, "audit": desk.audit, "report": desk.report}


def reply(desk, code=200, message=""):
    return JSONResponse(view(desk) | {"message": message}, status_code=code, headers={"cache-control": "no-store"})


@app.exception_handler(Refused)
def refused(request: Request, exc):
    with lock:
        return reply(at(request.headers.get("x-visit", "shared")), 409, str(exc))


@app.exception_handler(RequestValidationError)
def unreadable(request: Request, _):
    with lock:
        return reply(at(request.headers.get("x-visit", "shared")[:64]), 422,
                     "That request could not be read. Reload the page and try again.")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state(x_visit: Visit = "shared"):
    with lock:
        return reply(at(x_visit))


@app.post("/api/reset")
def reset(x_visit: Visit = "shared"):
    with lock:
        desks.pop(x_visit, None)
        return reply(at(x_visit), message="Sample data reset. Press Investigate.")


@app.post("/api/investigate")
def investigate(x_visit: Visit = "shared"):
    with lock:
        desk = at(x_visit)
        desk.need("new")
    # Outside the lock: a slow model must not freeze the page for other visitors.
    summary = ai.summarise(EVENTS, footholds(EVENTS))
    with lock:
        if at(x_visit) is not desk:
            raise Refused("The sample data was reset in the meantime. Press Investigate.")
        desk.investigate(summary)
        return reply(desk, message=f"Found {len(desk.held)} things the attacker still has. "
                                   "Untick what you do not want, then approve.")


@app.post("/api/approve")
def approve(body: Approval, x_visit: Visit = "shared"):
    with lock:
        desk = at(x_visit)
        desk.approve(body.actions, body.digest)
        return reply(desk, message=f"{len(desk.approved)} of {len(desk.held)} actions approved. Nothing new has run yet.")


@app.post("/api/run")
def run(x_visit: Visit = "shared"):
    with lock:
        desk = at(x_visit)
        lost = desk.run()
        if not lost:
            return reply(desk, message="All accepted. Accepted is not confirmed: check the live state.")
        steps = ", ".join(f"{h['do']} ({h['system']})" for h in desk.held if h["id"] in lost)
        return reply(desk, 424, f"No reply in time: {steps}. It may or may not have happened. Check the live state.")


@app.post("/api/check")
def check(x_visit: Visit = "shared"):
    with lock:
        desk = at(x_visit)
        if desk.check_and_retry():
            return reply(desk, 424, "Some approved steps are still not confirmed. They stay open.")
        left = [h["do"] for h in desk.held if desk.status[h["id"]] != "verified"]
        return reply(desk, message=f"Not approved, so still open: {', '.join(left)}." if left else
                     "Every item is confirmed gone by reading each system. You can close the incident.")


@app.post("/api/close")
def close(x_visit: Visit = "shared"):
    with lock:
        desk = at(x_visit)
        desk.close()
        return reply(desk, message="Incident closed. The write-up is below. Reset sample data starts again.")


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
