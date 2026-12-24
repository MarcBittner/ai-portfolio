import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import replay as engine
from . import report
from .tickets import FIXES, TICKETS

app = FastAPI(title="OT inventory defect replay")


class Candidate(BaseModel):
    fixes: list[str] = []


class Run(Candidate):
    ticket: str


class Export(Run):
    redact: bool = True


def _known(fixes, ticket_id=None):
    if set(fixes) - set(FIXES):
        raise HTTPException(422, "unknown fix")
    if ticket_id is not None and engine.ticket(ticket_id) is None:
        raise HTTPException(404, "unknown ticket")
    return list(set(fixes))


@app.get("/health")
def health():
    return {"status": "ok", "consumer": Path(os.environ.get("REPLAY_BIN", "./consumer")).exists()}


@app.get("/api/tickets")
def tickets():
    return {"fixes": FIXES, "tickets": [{**t, "events": len(t["events"])} for t in TICKETS]}


@app.post("/api/replay")
def run_replay(body: Run):
    return engine.replay(body.ticket, _known(body.fixes, body.ticket))


@app.post("/api/validate")
def run_validate(body: Candidate):
    return engine.validate(_known(body.fixes))


@app.post("/api/report")
def run_report(body: Export):
    return report.build(body.ticket, _known(body.fixes, body.ticket), body.redact)


_dist = os.environ.get("WEB_DIST", "web/dist")
if Path(_dist).is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="web")
