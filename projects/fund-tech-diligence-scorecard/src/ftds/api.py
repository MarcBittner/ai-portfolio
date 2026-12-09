import threading
import time
import uuid
from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ftds import __version__, engine, evalrun, gateway, model
from ftds.controls import CONTROLS
from ftds.data import PACKS, lines

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}
AUDIT: deque = deque(maxlen=50)

app = FastAPI(title="fund-tech-diligence-scorecard", version=__version__)


class Review(BaseModel):
    accepted: dict[str, str] = Field(default_factory=dict, max_length=60)


class Approval(Review):
    approver: str = Field(default="", max_length=60)
    quarantine_seen: bool = False
    open_proposals: int = Field(default=0, ge=0)


def _pack(pid: str) -> str:
    if pid not in PACKS:
        raise HTTPException(404, "unknown sample firm")
    return pid


def _card(pid: str, accepted: dict) -> dict:
    try:
        return engine.scorecard(_pack(pid), accepted)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _spawn(fn) -> dict:
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 80:
        JOBS.pop(next(iter(JOBS)))

    def work():
        try:
            JOBS[job] = fn() | {"state": "done"}
        except Exception as e:
            JOBS[job] = {"state": "done", "ok": False, "note": f"Model step failed ({type(e).__name__}). The rule result stands."}

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


def _call(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str | None, dict]:
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=max_tokens)
    except RuntimeError as e:
        return None, {"ok": False, "note": f"Model not used: {e}. The rule result stands."}
    meta = {"model": {k: g[k] for k in ("tier", "label", "model", "ms")}}
    if g["tier"] == "offline":
        return None, meta | {"ok": False, "note": "The gateway answered from its offline tier (no language model). The rule result stands."}
    return g["text"], meta


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "packs": len(PACKS)}


@app.get("/api/state")
def state() -> dict:
    return {"gateway": bool(gateway.URL), "controls": {k: v["title"] for k, v in CONTROLS.items()},
            "packs": {k: {"name": v["name"], "kind": v["kind"], "ask": v["ask"],
                          "docs": [{"id": d["id"], "title": d["title"], "lines": [{"id": ln["id"], "text": ln["text"]} for ln in d["lines"]]}
                                   for d in v["docs"]]} for k, v in PACKS.items()}}


@app.post("/api/scorecard/{pid}")
def scorecard(pid: str, body: Review) -> dict:
    return _card(pid, body.accepted)


@app.post("/api/read/{pid}")
def read(pid: str, request: Request) -> dict:
    sent, visitor = model.unread(lines(_pack(pid))), _visitor(request)

    def work():
        text, meta = _call(*model.read_prompt([ln["text"] for ln in sent]), visitor, 100)
        if text is None:
            return meta
        proposals, rejected = model.parse_read(text, sent)
        return meta | {"ok": True, "proposals": proposals, "rejected": rejected}

    return {"sent": [ln["id"] for ln in sent]} | _spawn(work)


@app.post("/api/note/{pid}")
def note(pid: str, body: Review, request: Request) -> dict:
    card, visitor = _card(pid, body.accepted), _visitor(request)
    facts = model.note_facts(card)

    def work():
        text, meta = _call(model.NOTE_SYSTEM, facts, visitor, 90)
        if text is None:
            return meta
        ok, why = model.verify_note(text, card)
        return meta | {"ok": ok, "text": text, "check": why}

    return {"facts": facts} | _spawn(work)


@app.post("/api/eval/model")
def eval_model(request: Request) -> dict:
    sent, visitor = evalrun.held_out_lines(), _visitor(request)

    def work():
        text, meta = _call(*model.read_prompt([ln["text"] for ln in sent]), visitor, 120)
        if text is None:
            return meta
        proposals, rejected = model.parse_read(text, sent)
        return meta | {"ok": True, "score": evalrun.model_on_held_out(proposals), "rejected": rejected}

    return _spawn(work)


@app.post("/api/approve/{pid}")
def approve(pid: str, body: Approval) -> dict:
    card = _card(pid, body.accepted)
    blockers = []
    if not body.approver.strip():
        blockers.append("a named approver is required")
    if body.open_proposals:
        blockers.append(f"{body.open_proposals} model proposals have not been accepted or dismissed")
    if card["quarantined"] and not body.quarantine_seen:
        blockers.append("the planted instruction in the evidence has not been acknowledged")
    AUDIT.appendleft({"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "firm": card["name"],
                      "approver": body.approver.strip() or "(none)", "result": "refused" if blockers else "approved",
                      "score": card["score"], "why": "; ".join(blockers)})
    return {"approved": not blockers, "blockers": blockers,
            "plan": None if blockers else engine.plan_text(card, body.approver.strip()), "audit": list(AUDIT)[:8]}


@app.get("/api/eval")
def evals() -> dict:
    return evalrun.report()


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
