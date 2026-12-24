"""HTTP surface. Each visitor works on a private in-memory copy of the company."""
from __future__ import annotations

import csv
import io
import secrets
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import data, drafts, engine

MAX_VISITORS = 300
MODEL_CALLS_PER_VISITOR = 20
app = FastAPI(title="CJIS and SOC 2 readiness desk", docs_url=None, redoc_url=None)
_sessions: OrderedDict[str, dict] = OrderedDict()


def session(request: Request, response: Response) -> tuple[str, dict]:
    sid = request.cookies.get("sid", "")
    if sid not in _sessions:
        sid = secrets.token_hex(16)
        _sessions[sid] = engine.new_state()
        while len(_sessions) > MAX_VISITORS:
            _sessions.popitem(last=False)
        response.set_cookie("sid", sid, httponly=True, samesite="lax", max_age=86400)
    _sessions.move_to_end(sid)
    response.headers["Cache-Control"] = "private, no-store"
    return sid, _sessions[sid]


def view(state: dict) -> dict:
    rows = engine.control_rows(state)
    return {
        "today": data.TODAY.isoformat(),
        "summary": engine.summary(rows),
        "controls": [{**r, "frameworks": engine.frameworks(r)} for r in rows],
        "users": state["users"],
        "devices": state["devices"],
        "roadmap": engine.roadmap(rows),
        "requests": [{"id": i, "from": who, "question": q, "controls": list(c)} for i, who, q, c in data.REQUESTS],
        "log": state["log"][-8:],
    }


class Action(BaseModel):
    action: str
    target: str


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/state")
def state(request: Request, response: Response) -> dict:
    return view(session(request, response)[1])


@app.post("/api/action")
def action(body: Action, request: Request, response: Response) -> dict:
    _, current = session(request, response)
    try:
        engine.act(current, body.action, body.target)
    except KeyError as e:
        raise HTTPException(404, "No such record.") from e
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    return view(current)


@app.post("/api/draft/{request_id}")
def draft(request_id: str, request: Request, response: Response) -> dict:
    sid, current = session(request, response)
    used = current.get("model_calls", 0)
    current["model_calls"] = used + 1
    try:
        return drafts.draft(current, request_id, visitor=sid, use_model=used < MODEL_CALLS_PER_VISITOR)
    except KeyError as e:
        raise HTTPException(404, "No such request.") from e


@app.post("/api/reset")
def reset(request: Request, response: Response) -> dict:
    sid, current = session(request, response)
    _sessions[sid] = {**engine.new_state(), "model_calls": current.get("model_calls", 0)}
    return view(_sessions[sid])


@app.get("/api/packet")
def packet(request: Request, response: Response) -> Response:
    sid, current = session(request, response)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["control", "title", "soc2", "cjis", "nist_800_53", "status", "owner",
                     "evidence", "collected", "exceptions"])
    for r in engine.control_rows(current):
        writer.writerow([r["id"], r["title"], r["soc2"], r["cjis"], r["nist"], r["status"], r["owner"],
                         " ".join(e["id"] for e in r["evidence"]),
                         " ".join(e["collected"] for e in r["evidence"]), "; ".join(r["exceptions"])])
    reply = Response(out.getvalue(), media_type="text/csv", headers={
        "Content-Disposition": 'attachment; filename="auditor-packet.csv"', "Cache-Control": "private, no-store"})
    if request.cookies.get("sid") != sid:
        reply.set_cookie("sid", sid, httponly=True, samesite="lax", max_age=86400)
    return reply


@app.exception_handler(Exception)
def unhandled(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse({"detail": "Something went wrong on our side."}, status_code=500)
