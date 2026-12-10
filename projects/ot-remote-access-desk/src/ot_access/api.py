from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, evaluate, llm, parse, review, world
from .broker import Broker, verify

app = FastAPI(title="ot-remote-access-desk", version=__version__)
broker = Broker()
STATIC = Path(__file__).parent / "static"


class Ask(BaseModel):
    who: str
    text: str = Field(min_length=3, max_length=600)
    use_model: bool = False


class Approve(BaseModel):
    approver: str


class Command(BaseModel):
    device: str
    register_name: str
    value: float | None = Field(default=None, allow_inf_nan=False)


class Advance(BaseModel):
    minutes: int = Field(ge=1, le=240)


def _visitor(req: Request) -> str:
    return req.headers.get("x-forwarded-for", "").split(",")[0].strip()


def _need(rid: str) -> dict:
    if rid not in broker.requests:
        raise HTTPException(404, "unknown request (the demo may have been reset)")
    return broker.requests[rid]


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.gateway_url())}


@app.get("/api/state")
def state():
    with broker.lock:
        return {"minute": broker.now, "devices": {k: {**v, "registers": broker.registers[k]}
                                                  for k, v in world.DEVICES.items()},
                "people": world.PEOPLE, "tickets": world.TICKETS,
                "requests": list(broker.requests.values()), "record": broker.record,
                "chain": verify(broker.record)}


@app.post("/api/requests")
def create(a: Ask, req: Request):
    if a.who not in world.PEOPLE:
        raise HTTPException(422, "unknown person")
    return broker.request(a.who, a.text, parse.parse(a.text, a.use_model, _visitor(req)))


@app.post("/api/requests/{rid}/approve")
def approve(rid: str, body: Approve):
    _need(rid)
    try:
        return broker.approve(rid, body.approver)
    except ValueError as e:
        raise HTTPException(403, str(e)) from e


@app.post("/api/requests/{rid}/command")
def command(rid: str, c: Command):
    _need(rid)
    return broker.command(rid, c.device, c.register_name, c.value)


@app.post("/api/requests/{rid}/end")
def end(rid: str):
    _need(rid)
    return broker.end(rid, "op-lee")


@app.get("/api/requests/{rid}/review")
def get_review(rid: str, req: Request, use_model: bool = False):
    r = _need(rid)
    return review.write(r, list(broker.record), use_model, _visitor(req))


@app.post("/api/tamper")
def tamper():
    """Edits a copy of the record, never the real one, to show the check catching it."""
    with broker.lock:
        copy = deepcopy(broker.record)
    if not copy:
        raise HTTPException(409, "nothing recorded yet")
    target = next((e for e in copy if e["kind"] == "blocked"), copy[0])
    target["detail"] = "nothing to see here"
    return {"edited_entry": target["n"], **verify(copy)}


@app.post("/api/advance")
def advance(a: Advance):
    broker.advance(a.minutes)
    return {"minute": broker.now}


@app.post("/api/reset")
def reset():
    broker.reset()
    return {"ok": True}


@app.get("/api/eval")
def eval_run():
    return evaluate.run()
