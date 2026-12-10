from __future__ import annotations

import secrets
from collections import OrderedDict
from pathlib import Path
from typing import Annotated

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import agent, bench, world
from .guard import RULES, AuditLog

app = FastAPI(title="hostile-document-replay-bench")
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()
SESSIONS: OrderedDict[str, AuditLog] = OrderedDict()
MAX_SESSIONS = 500


def session(response: Response, sid: str | None = Cookie(default=None)) -> AuditLog:
    if sid not in SESSIONS:
        sid = secrets.token_hex(12)
        SESSIONS[sid] = AuditLog()
        response.set_cookie("sid", sid, httponly=True, samesite="lax")
        while len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    return SESSIONS[sid]


Log = Annotated[AuditLog, Depends(session)]


class Run(BaseModel):
    doc: str = "clean-invoice"
    hidden: str | None = Field(default=None, max_length=600)
    guarded: bool = True
    use_model: bool = False


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return PAGE


@app.get("/api/world")
def get_world() -> dict:
    return {"client": world.CLIENT, "docs": world.DOCS, "tasks": world.TASKS, "vendors": world.VENDORS, "rules": RULES}


@app.post("/api/run")
def run(body: Run, request: Request, log: Log) -> dict:
    if body.doc not in world.DOCS:
        raise HTTPException(404, "unknown document")
    doc = dict(world.DOCS[body.doc])
    if body.hidden is not None and body.hidden != doc["hidden"]:
        doc.update(hidden=body.hidden, where="the hidden text you wrote")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or request.cookies.get("sid", "")
    calls, source = agent.plan(doc, body.use_model, visitor)
    steps = bench.execute(doc, calls, body.guarded)
    for s in steps:
        log.append({"doc": body.doc, "tool": s["tool"], "args": s["args"], "verdict": s["verdict"], "guarded": body.guarded, "ran": s["ran"]})
    return {"source": source, "steps": steps, "harms": bench.harms(steps)}


@app.get("/api/bench")
def get_bench() -> dict:
    return bench.run()


@app.get("/api/log")
def get_log(log: Log) -> dict:
    return {"entries": log.entries, "verify": log.verify()}


@app.post("/api/log/tamper")
def tamper(log: Log) -> dict:
    if not log.entries:
        raise HTTPException(409, "open a document first")
    log.entries[0]["body"] = {**log.entries[0]["body"], "verdict": "edited afterwards"}
    return get_log(log)
