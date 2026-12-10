from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm, phases, review
from .cases import BY_ID, PR, QUEUE, File
from .evaluate import run as run_eval
from .gate import decide

app = FastAPI(title="health-agent-merge-gate", version="0.1.0")
STATIC = Path(__file__).parent / "static"
STATES: OrderedDict[str, phases.State] = OrderedDict()


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _state(req: Request) -> phases.State:
    key = req.headers.get("x-session", "")[:64] or _visitor(req)
    if key not in STATES:
        STATES[key] = phases.State()
        while len(STATES) > 200:
            STATES.popitem(last=False)
    return STATES[key]


def _result(p: PR, req: Request) -> dict[str, Any]:
    d = decide(p)
    s = _state(req)
    merges = phases.may_auto_merge(s, d["lane"], [f.path for f in p.files])
    return {"id": p.id, "title": p.title, "agent_says": p.agent_says, "files": [{"path": f.path, "diff": f.diff} for f in p.files],
            **d, "phase": s.phase, "merges_itself": merges}


class Paste(BaseModel):
    path: str = Field("api/routes/new.py", max_length=120)
    diff: str = Field(min_length=1, max_length=4000)


class Review(Paste):
    id: str = Field("", max_length=20)
    diff: str = Field("", max_length=4000)


def _pasted(path: str, diff: str) -> PR:
    return PR("YOURS", "Your change", "(none)", (File(path, diff),), "")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/queue")
def queue() -> list[dict[str, str]]:
    return [{"id": p.id, "title": p.title, "lane": decide(p)["lane"]} for p in QUEUE]


@app.get("/api/prs/{pid}")
def get_pr(pid: str, request: Request) -> dict[str, Any]:
    if pid not in BY_ID:
        raise HTTPException(404, "unknown pull request")
    return _result(BY_ID[pid], request)


@app.post("/api/check")
def check(body: Paste, request: Request) -> dict[str, Any]:
    return _result(_pasted(body.path, body.diff), request)


@app.post("/api/review")
def model_review(body: Review, request: Request) -> dict[str, Any]:
    if body.id and body.id not in BY_ID:
        raise HTTPException(404, "unknown pull request")
    p = BY_ID[body.id] if body.id else _pasted(body.path, body.diff)
    r = review.review(p, _visitor(request))
    lane = decide(p)["lane"]
    return {**r, "lane_before": lane, "lane_after": review.apply(lane, r["concerns"])}


@app.get("/api/phases")
def get_phases(request: Request) -> dict[str, Any]:
    return phases.view(_state(request))


@app.post("/api/clawback")
def clawback(request: Request) -> dict[str, Any]:
    s = _state(request)
    steps = phases.clawback(s, "a merged agent change exposed another member's records")
    return {"steps": steps, **phases.view(s)}


@app.post("/api/reset")
def reset(request: Request) -> dict[str, Any]:
    s = _state(request)
    s.__dict__.update(phases.State().__dict__)
    return phases.view(s)


@app.get("/api/eval")
def evaluation() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
