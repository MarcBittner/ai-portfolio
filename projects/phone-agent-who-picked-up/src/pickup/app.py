"""The web app. It keeps nothing about a visitor: the one setting travels in the address."""

import os
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from . import diagram, guard, labels
from .calls import BY_NUMBER, CALLS, TRAPS
from .compare import run_all
from .replay import LISTEN_CHOICES, START_LISTEN, replay

app = FastAPI(title="Who picked up?", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"
CHART_FILE = Path(__file__).parent / "data" / "call_agent.scxml"
_live = {"at": -1e9, "url": None, "answers": {}}


def wording():
    """The gateway's sentences, asked for at most once a minute; recorded ones otherwise."""
    url = os.environ.get("LLM_GATEWAY_URL")
    if url != _live["url"] or time.monotonic() - _live["at"] > 60:
        _live.update(at=time.monotonic(), url=url, answers=guard.live_wording())
    return _live["answers"]


def listening_time(listen: float = Query(START_LISTEN)):
    if listen not in LISTEN_CHOICES:
        raise HTTPException(422, "listen must be 0.5 to 4 seconds in steps of 0.25")
    return listen


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/calls")
def calls():
    results = [replay(c, START_LISTEN) for c in CALLS]
    first = next((r for r in results if not r["reached"]), None)
    first = first or next((r for r in results if r["wrong_turn"]), results[0])
    return {
        "start": START_LISTEN, "first": first["number"],
        "calls": [{"number": c.number, "clinic": c.clinic, "title": c.title, "split": c.split,
                   "trap": TRAPS[c.trap] if c.trap else ""} for c in CALLS],
        "kinds": {k or "": v for k, v in labels.KINDS.items()},
        "parts": labels.PARTS, "states": labels.STATES, "steps": labels.STEPS,
    }


@app.get("/api/chart")
def chart():
    return {"lanes": diagram.lanes()}


@app.get("/chart.scxml")
def chart_file():
    return FileResponse(CHART_FILE, media_type="application/xml")


@app.get("/api/call/{number}")
def one_call(number: int, listen: float = Query(START_LISTEN)):
    listen = listening_time(listen)
    if number not in BY_NUMBER:
        raise HTTPException(404, "there is no such call")
    live = wording()
    return replay(BY_NUMBER[number], listen, wording=live or None, source="live" if live else "recorded")


@app.get("/api/run")
def run(listen: float = Query(START_LISTEN)):
    return run_all(listening_time(listen))


def main():
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
