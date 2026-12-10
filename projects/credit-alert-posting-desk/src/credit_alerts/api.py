from __future__ import annotations

import contextlib
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from credit_alerts import __version__, words
from credit_alerts.data import AS_OF, CONSUMERS, CRASH_AT, FEED, SCORE_THRESHOLD, TYPES
from credit_alerts.evaluate import evaluate
from credit_alerts.pipeline import Crash, Pipeline, reconcile

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="credit-alert-posting-desk", version=__version__)
DESKS: OrderedDict[str, Pipeline] = OrderedDict()
IDS = {e["event_id"] for e in FEED}


class RunReq(BaseModel):
    mode: str = "keyed"
    crash: bool = False


class AlertReq(BaseModel):
    alert_id: str


def _sid(request: Request) -> str:
    return request.headers.get("x-session", "default")[:40]


def pipe(request: Request) -> Pipeline:
    sid = _sid(request)
    if sid not in DESKS:
        DESKS[sid] = Pipeline()
    DESKS.move_to_end(sid)
    while len(DESKS) > 50:
        DESKS.popitem(last=False)
    return DESKS[sid]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def view(p: Pipeline) -> dict:
    return {"mode": p.mode, "crashed": p.crashed, "offset": p.offset, "deliveries": p.deliveries,
            "alerts": list(p.alerts.values()), "report": reconcile(p, IDS)}


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return {"as_of": AS_OF, "feed": FEED, "consumers": CONSUMERS, "types": TYPES, "crash_at": CRASH_AT,
            "score_threshold": SCORE_THRESHOLD}


@app.post("/api/run")
def run(req: RunReq, request: Request):
    if req.mode not in ("keyed", "naive"):
        raise HTTPException(400, "mode must be keyed or naive")
    p = Pipeline(req.mode)
    DESKS[_sid(request)] = p
    with contextlib.suppress(Crash):
        p.process(FEED, crash_at=CRASH_AT if req.crash else None)
    return view(p)


@app.post("/api/resume")
def resume(request: Request):
    p = pipe(request)
    if not p.crashed:
        raise HTTPException(409, "nothing to resume: the last run finished")
    p.resume(FEED)
    return view(p)


@app.post("/api/replay")
def replay(request: Request):
    p = pipe(request)
    if p.crashed:
        raise HTTPException(409, "resume the interrupted run first")
    p.process(FEED, label="replay")
    return view(p)


@app.get("/api/view")
def get_view(request: Request):
    return view(pipe(request))


@app.post("/api/notice")
def notice(req: AlertReq, request: Request):
    p = pipe(request)
    a = p.alerts.get(req.alert_id)
    if not a:
        raise HTTPException(404, "unknown alert in this session")
    return {"alert": a, **words.draft_notice(a, _visitor(request))}


@app.post("/api/brief")
def brief(request: Request):
    p = pipe(request)
    if not p.deliveries:
        raise HTTPException(409, "run the pipeline first")
    return words.draft_brief(reconcile(p, IDS), _visitor(request))


@app.get("/api/eval")
def eval_():
    return evaluate()
