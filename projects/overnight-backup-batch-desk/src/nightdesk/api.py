import time
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import ai, data
from .engine import BY_ID, Refused, Shift

app = FastAPI(title="Overnight backup and batch desk")
STATIC = Path(__file__).parent / "static"
MAX_SHIFTS, VISITOR_CALLS, DAY_CALLS = 200, 30, 600
shifts: "OrderedDict[str, Shift]" = OrderedDict()
calls: dict = {}


class Step(BaseModel):
    kind: str
    restore_point: str = ""


class Escalation(BaseModel):
    team: str


class Job(BaseModel):
    job: str


class Paste(BaseModel):
    text: str = Field(max_length=4000)


def shift(visitor: str) -> Shift:
    key = visitor[:64] or "anonymous"
    if key not in shifts:
        shifts[key] = Shift()
        while len(shifts) > MAX_SHIFTS:
            shifts.popitem(last=False)
    shifts.move_to_end(key)
    return shifts[key]


def model_allowed(visitor: str) -> bool:
    day = int(time.time() // 86400)
    if calls.get("day") != day:
        calls.clear()
        calls["day"] = day
    if calls.get(visitor, 0) >= VISITOR_CALLS or calls.get("all", 0) >= DAY_CALLS:
        return False
    calls[visitor] = calls.get(visitor, 0) + 1
    calls["all"] = calls.get("all", 0) + 1
    return True


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused):
    return JSONResponse({"detail": str(exc)}, status_code=409)


def known(iid: str) -> str:
    if iid not in BY_ID:
        raise HTTPException(404, "No such incident.")
    return iid


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/shift")
def state(x_visitor: str = Header("")):
    s = shift(x_visitor)
    return {"now": s.facts()["as_of"], "queue": s.queue(), "batch": s.batch(), "backups": s.backups(),
            "report": s.report(), "teams": data.TEAMS}


@app.get("/api/incidents/{iid}")
def incident(iid: str, x_visitor: str = Header("")):
    return shift(x_visitor).incident(known(iid))


@app.post("/api/incidents/{iid}/step")
def step(iid: str, body: Step, x_visitor: str = Header("")):
    return shift(x_visitor).run_step(known(iid), body.kind, body.restore_point)


@app.post("/api/incidents/{iid}/escalate")
def escalate(iid: str, body: Escalation, x_visitor: str = Header("")):
    return shift(x_visitor).escalate(known(iid), body.team)


@app.post("/api/incidents/{iid}/read-log")
def read_incident(iid: str, x_visitor: str = Header("")):
    return ai.read_log(BY_ID[known(iid)]["log"], x_visitor[:64], model_allowed(x_visitor[:64]))


@app.post("/api/read-log")
def read_pasted(body: Paste, x_visitor: str = Header("")):
    lines = [line.strip() for line in body.text.splitlines() if line.strip()]
    if not lines:
        raise HTTPException(422, "Paste at least one log line.")
    return ai.read_log(lines, x_visitor[:64], model_allowed(x_visitor[:64]))


@app.post("/api/rerun")
def rerun(body: Job, x_visitor: str = Header("")):
    return {"detail": shift(x_visitor).rerun(body.job)}


@app.post("/api/handoff")
def handoff(x_visitor: str = Header("")):
    s = shift(x_visitor)
    return ai.handoff(s.facts(), s.plain_note(), s.report()["open_items"], x_visitor[:64],
                      model_allowed(x_visitor[:64]))


@app.post("/api/reset")
def reset(x_visitor: str = Header("")):
    shifts.pop(x_visitor[:64] or "anonymous", None)
    return {"ok": True}
