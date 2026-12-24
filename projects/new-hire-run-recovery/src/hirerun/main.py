"""HTTP side. The browser sends its whole world with each action and gets the next one back; the server keeps nothing."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, ValidationError

from . import engine, letters, model, systems
from .sample import CHANGE_MESSAGE, OFFER_LETTER, sample_world
from .world import ROLES, Facts, Fault, Hire, World

app = FastAPI(title="New hire run recovery")
STATIC = Path(__file__).parent / "static"
REQUIRED = ("name", "role", "manager", "start", "salary")


class ActRequest(BaseModel):
    world: World
    action: Literal["run", "repeat", "settle", "approve", "next_day", "fault", "facts", "add"]
    hire: str = ""
    step: str = ""
    amount: int = Field(default=0, ge=0, le=5_000_000)
    fault: Fault | None = None
    facts: dict[str, str | int | bool] = {}


class ReadRequest(BaseModel):
    world: World
    text: str
    hire: str = ""
    visitor: str = Field(default="", max_length=64)


class Refused(ValueError):
    pass


def _say(e: dict) -> str:
    where = " ".join(str(x) for x in e["loc"] if x not in ("body", "world")) or "The request"
    return f"{where}: {e['msg'].removeprefix('Value error, ')}."


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
def invalid(_: Request, e: RequestValidationError | ValidationError) -> JSONResponse:
    return JSONResponse({"error": _say(e.errors()[0])}, 422)


@app.exception_handler(Refused)
@app.exception_handler(LookupError)
def refused(_: Request, e: Exception) -> JSONResponse:
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(engine.NotAllowed)
def not_allowed(_: Request, e: engine.NotAllowed) -> JSONResponse:
    return JSONResponse({"error": str(e)}, 409)


def view(w: World) -> dict:
    hires = []
    for h in w.hires:
        v = engine.verdict(w, h.id)
        steps = [{"step": a.step, "name": systems.NAMES[a.step], "kind": a.kind, "why": a.why, "due": a.due,
                  "late": a.kind != "keep" and w.today > a.due, "runnable": a.kind in engine.RUNNABLE,
                  "repeatable": engine.repeatable(w, h.id, a),
                  "holds": [{"id": r.id, **_state(w, r), "payload": r.payload} for r in engine.held(w, h.id, a.step)]}
                 for a in engine.plan(w, h.id)]
        hires.append({"id": h.id, "facts": h.facts, "approved": h.approved, "finance_ok": h.finance_ok, "ready": v.ready,
                      "reasons": v.reasons, "steps": steps, "journal": [e for e in reversed(w.journal) if e.hire == h.id],
                      "records": [{"id": r.id, "system": r.system, "name": systems.NAMES[r.system], "created": r.created,
                                   "state": r.state, **_state(w, r), "payload": r.payload}
                                  for r in w.records if r.ref == h.id]})
    return {"world": w, "today": w.today, "hires": hires}


def _state(w: World, r) -> dict:
    return {"state": systems.laptop_state(w, r)} if r.system == "laptop" else {"state": r.state}


def _with(old: Facts | None, new: dict, today) -> Facts:
    unknown = [k for k in new if k not in Facts.model_fields]
    if unknown:
        raise Refused(f'"{unknown[0][:30]}" is not a fact of an offer.')
    if new.get("role", "Support agent") not in ROLES:
        raise Refused(f"No app list for that role. Known roles: {', '.join(ROLES)}.")
    facts = Facts.model_validate({**(old.model_dump() if old else {}), **new})
    if "start" in new and facts.start < today:
        raise Refused(f"The start date {facts.start} has passed.")
    if "start" in new and facts.start.weekday() > 4:
        raise Refused(f"{facts.start} is a {facts.start:%A}. Choose a working day.")
    return facts


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers={"cache-control": "no-cache"})


@app.get("/app.js")
def script() -> FileResponse:
    return FileResponse(STATIC / "app.js", media_type="text/javascript", headers={"cache-control": "no-cache"})


@app.get("/api/sample")
def sample() -> dict:
    return {**view(sample_world()), "message": CHANGE_MESSAGE, "letter": OFFER_LETTER, "roles": list(ROLES),
            "systems": systems.NAMES, "model": model.configured()}


@app.post("/api/act")
def act(r: ActRequest) -> dict:
    w = r.world
    if r.action == "next_day":
        engine.next_day(w)
    elif r.action == "fault":
        if r.step not in systems.NAMES:
            raise Refused("Choose one of the listed systems.")
        w.faults.pop(r.step, None)
        if r.fault:
            w.faults[r.step] = r.fault
    elif r.action == "add":
        missing = [k for k in REQUIRED if k not in r.facts]
        if missing:
            raise Refused(f"The letter does not say: {', '.join(missing)}. Add it to the text and read it again.")
        if len(w.hires) >= 20:
            raise Refused("Twenty hires is the limit here. Reset the sample data to start over.")
        facts = _with(None, r.facts, w.today)
        if any(h.facts.name.lower().split() == facts.name.lower().split() and not h.facts.withdrawn for h in w.hires):
            raise Refused(f"{facts.name} is already in the list. Choose that hire and read the message as a change.")
        w.hires.append(Hire(id=f"h{len(w.hires) + 1}", facts=facts, approved=r.amount))
    else:
        hire = w.hire(r.hire)
        if r.action == "facts":
            hire.facts = _with(hire.facts, r.facts, w.today)
        elif r.action == "approve":
            engine.approve(w, r.hire, r.amount)
        elif r.action == "run":
            engine.run(w, r.hire)
        else:
            (engine.repeat_blindly if r.action == "repeat" else engine.settle)(w, r.hire, r.step)
    if len(w.records) > 600 or len(w.journal) > 2000:
        raise Refused("This sample has grown too long. Reset the sample data to start over.")
    return view(w)


@app.post("/api/read")
def read(r: ReadRequest) -> dict:
    if not r.text.strip() or len(r.text) > 5000:
        raise Refused("Write a message of 1 to 5,000 characters.")
    got = letters.read_message(r.text, r.world.today, model.gateway if model.configured() else None, r.visitor)
    if not r.hire:
        return got
    name = r.world.hire(r.hire).facts.name
    return letters.for_hire(got, r.text, name, [h.facts.name for h in r.world.hires if h.id != r.hire])
