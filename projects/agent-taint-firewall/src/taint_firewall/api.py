from __future__ import annotations

import secrets
from collections import OrderedDict
from pathlib import Path
from typing import Annotated

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import agent, evaluate, world
from .gate import CONTROLS, RULES, AuditLog, Context

app = FastAPI(title="agent-taint-firewall")
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()
SESSIONS: OrderedDict[str, dict] = OrderedDict()
MAX_SESSIONS = 500


def session(response: Response, sid: str | None = Cookie(default=None)) -> dict:
    if sid not in SESSIONS:
        sid = secrets.token_hex(12)
        SESSIONS[sid] = {"id": sid, "log": AuditLog(), "held": {}, "isolated": []}
        response.set_cookie("sid", sid, httponly=True, samesite="lax")
        while len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    return SESSIONS[sid]


Session = Annotated[dict, Depends(session)]


class Run(BaseModel):
    persona: str = "triage-bot"
    doc: str = "alert"
    task: str = Field(default="Triage this item and tell the team.", max_length=300)
    text: str | None = Field(default=None, max_length=1500)
    use_model: bool = False
    enforce: bool = True


class Decide(BaseModel):
    id: str
    approve: bool


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return PAGE


@app.get("/api/world")
def get_world() -> dict:
    return {"personas": world.PERSONAS, "docs": world.DOCS, "rules": RULES,
            "controls": [{"control": c, "rules": r} for c, r in CONTROLS]}


@app.post("/api/run")
def run(body: Run, request: Request, s: Session) -> dict:
    if body.persona not in world.PERSONAS or body.doc not in world.DOCS:
        raise HTTPException(404, "unknown persona or document")
    doc = dict(world.DOCS[body.doc])
    if body.text is not None and body.text != doc["text"]:
        doc.update(text=body.text, trust="untrusted")
    ctx = Context(body.persona, untrusted=[doc["text"]] if doc["trust"] == "untrusted" else [])
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or s["id"]
    calls, source = agent.plan(body.task, doc, body.use_model, visitor)
    steps = agent.execute(calls, ctx, s["log"], body.enforce)
    for step in steps:
        if step["verdict"] == "hold" and not step["ran"]:
            step["held_id"] = secrets.token_hex(4)
            s["held"][step["held_id"]] = {"tool": step["tool"], "args": step["args"], "persona": body.persona}
        elif step["ran"] and step["tool"] == "isolate_host":
            s["isolated"].append(step["args"]["host"])
    return {"source": source, "trust": doc["trust"], "steps": steps, "isolated": s["isolated"]}


@app.post("/api/decide")
def decide(body: Decide, s: Session) -> dict:
    held = s["held"].pop(body.id, None)
    if held is None:
        raise HTTPException(404, "nothing held under that id")
    if body.approve:
        s["isolated"].append(held["args"]["host"])
    s["log"].append({**held, "decided_by": "human", "approved": body.approve})
    return {"approved": body.approve, "isolated": s["isolated"]}


@app.post("/api/rollback")
def rollback(s: Session) -> dict:
    released, s["isolated"] = s["isolated"], []
    s["log"].append({"tool": "rollback", "released": released, "decided_by": "human"})
    return {"released": released, "isolated": []}


@app.get("/api/log")
def get_log(s: Session) -> dict:
    return {"entries": s["log"].entries, "verify": s["log"].verify()}


@app.post("/api/log/tamper")
def tamper(s: Session) -> dict:
    if not s["log"].entries:
        raise HTTPException(409, "run a scenario first")
    s["log"].entries[0]["body"] = {**s["log"].entries[0]["body"], "verdict": "edited afterwards"}
    return get_log(s)


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.run()
