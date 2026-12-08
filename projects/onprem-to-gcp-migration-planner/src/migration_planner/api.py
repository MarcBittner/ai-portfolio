from __future__ import annotations

import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import artifacts, brief, data, llm, notes, plan
from .evaluate import run as run_eval

app = FastAPI(title="onprem-to-gcp-migration-planner", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 300
_sessions: OrderedDict[str, dict[str, Any]] = OrderedDict()


def _session(sid: str) -> dict[str, Any]:
    s = _sessions.get(sid)
    if s is None:
        s = _sessions[sid] = {"resolved": [], "restored": [], "done": [], "extra": {}, "audit": []}
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return s


def _log(s: dict[str, Any], action: str, detail: str) -> None:
    s["audit"].append({"n": len(s["audit"]) + 1, "at": time.strftime("%H:%M:%S", time.gmtime()),
                       "action": action, "detail": detail})
    del s["audit"][:-100]


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class Sess(BaseModel):
    session: str = Field(default="anon", max_length=64)


class NoteReq(Sess):
    host: str | None = Field(default=None, max_length=40)
    note: str = Field(default="", max_length=800)
    use_llm: bool = False


class WaveReq(Sess):
    wave: int = Field(ge=1, le=20)
    use_llm: bool = False


class ResolveReq(Sess):
    id: str = Field(max_length=80)


def _view(sid: str) -> dict[str, Any]:
    s = _session(sid)
    rows = plan.assess(s["extra"])
    ws = plan.waves(rows)
    for w in ws:
        w["blockers"] = [{**b, "resolved": b["id"] in s["resolved"]} for b in plan.blockers(w, rows)]
        w["gate"] = plan.gate(w["id"], s["resolved"], s["done"], w["id"] in s["restored"], s["extra"])
        w["done"] = w["id"] in s["done"]
    return {"hosts": rows, "waves": ws, "summary": plan.summary(rows), "firewall": plan.firewall(),
            "audit": s["audit"]}


def _wave(view: dict[str, Any], wave: int) -> dict[str, Any]:
    w = next((w for w in view["waves"] if w["id"] == wave), None)
    if w is None:
        raise HTTPException(404, "no such wave")
    return w


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.post("/api/plan")
def plan_ep(req: Sess) -> dict[str, Any]:
    return _view(req.session)


@app.post("/api/note")
def note_ep(req: NoteReq, request: Request) -> dict[str, Any]:
    note = req.note
    if req.host:
        vm = next((v for v in data.VMS if v["name"] == req.host), None)
        if vm is None:
            raise HTTPException(404, "unknown host")
        note = vm["note"]
    if not note.strip():
        raise HTTPException(400, "give a note")
    r = notes.read(note, req.use_llm, _visitor(request))
    if req.host:
        s = _session(req.session)
        base = {f["flag"] for f in notes.rule_flags(note)}
        new = [f["flag"] for f in r["flags"] if f["flag"] not in base]
        if new and s["extra"].get(req.host) != new:
            s["extra"][req.host] = new
            _log(s, "plan updated", f"{req.host}: model added {', '.join(new)}")
    return {**r, "note": note}


@app.post("/api/resolve")
def resolve(req: ResolveReq) -> dict[str, Any]:
    s = _session(req.session)
    known = {b["id"] for w in _view(req.session)["waves"] for b in w["blockers"]}
    if req.id not in known:
        raise HTTPException(404, "unknown blocker")
    if req.id not in s["resolved"]:
        s["resolved"].append(req.id)
        _log(s, "blocker resolved", req.id)
    return _view(req.session)


@app.post("/api/restore")
def restore(req: WaveReq) -> dict[str, Any]:
    s = _session(req.session)
    _wave(_view(req.session), req.wave)
    if req.wave not in s["restored"]:
        s["restored"].append(req.wave)
        _log(s, "restore rehearsal (simulated)", f"wave {req.wave}")
    return _view(req.session)


@app.post("/api/cutover")
def cutover(req: WaveReq) -> dict[str, Any]:
    s = _session(req.session)
    w = _wave(_view(req.session), req.wave)
    if w["done"]:
        raise HTTPException(409, "wave already cut over")
    if not w["gate"]["ready"]:
        why = "; ".join(f"{c['name']}: {c['detail']}" for c in w["gate"]["checks"] if not c["ok"])
        _log(s, "refused", f"wave {req.wave}: {why}")
        raise HTTPException(422, why)
    s["done"].append(req.wave)
    _log(s, "cut over (simulated)", f"wave {req.wave}: {', '.join(w['hosts'])}")
    return _view(req.session)


@app.post("/api/brief")
def brief_ep(req: WaveReq, request: Request) -> dict[str, str]:
    w = _wave(_view(req.session), req.wave)
    return brief.write(w, [b for b in w["blockers"] if not b["resolved"]], req.use_llm, _visitor(request))


ARTIFACTS = {"main.tf": artifacts.terraform, "cloudbuild.yaml": artifacts.cloudbuild, "runbook.md": artifacts.runbook}


@app.get("/api/artifact/{name}", response_class=PlainTextResponse)
def artifact(name: str, session: str = "anon") -> str:
    if name not in ARTIFACTS:
        raise HTTPException(404, "unknown artifact")
    return ARTIFACTS[name](plan.assess(_session(session)["extra"]))


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
