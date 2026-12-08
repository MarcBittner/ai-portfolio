from __future__ import annotations

import os
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import cluster as cl
from . import evaluate, intent, llm, narrate, scenarios, sizing
from . import reconcile as rc

STATIC = Path(__file__).parent / "static"


def _prewarm() -> None:
    for t in scenarios.INTENTS:
        intent.draft(t, visitor="prewarm", timeout=240)
    for kind in ("kv_oom", "quota", "no_capacity", "node_loss"):
        r = scenarios.run(kind, 0)
        narrate.narrate(r["spec"], r["diagnosis"], visitor="prewarm", timeout=240)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if llm.configured() and os.environ.get("PREWARM", "1") == "1":
        threading.Thread(target=_prewarm, daemon=True).start()
    yield


app = FastAPI(title="inference-operator-reconciler", version="0.1.0", lifespan=lifespan)
_sessions: OrderedDict[str, dict] = OrderedDict()
_eval_cache: dict = {}


def _session(sid: str) -> dict:
    sid = sid or "anon"
    if sid not in _sessions:
        _sessions[sid] = dict(cluster=cl.build(), audit=[], spec=None, diagnosis=None)
        while len(_sessions) > 200:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return _sessions[sid]


def _log(s: dict, who: str, what: str) -> None:
    s["audit"].append(dict(at=datetime.now(UTC).strftime("%H:%M:%S"), who=who, what=what))


def _view(s: dict) -> dict:
    c = s["cluster"]
    return dict(nodes=c.snapshot(), quota={t: dict(limit=q, used=c.used(t)) for t, q in cl.TENANT_QUOTA.items()},
                services={n: dict(spec=sp, ready=len(c.pods_of(n))) for n, sp in c.services.items()})


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": llm.configured()}


@app.get("/api/samples")
def samples():
    return dict(intents=scenarios.INTENTS, scenarios=scenarios.KINDS, models=sorted(sizing.MODELS), gpus=sizing.GPUS)


@app.get("/api/cluster")
def get_cluster(x_session: str = Header(default="")):
    return _view(_session(x_session))


@app.post("/api/reset")
def reset(x_session: str = Header(default="")):
    s = _session(x_session)
    s.update(cluster=cl.build(), audit=[], spec=None, diagnosis=None)
    return _view(s)


class Text(BaseModel):
    text: str


@app.post("/api/draft")
def draft(body: Text, x_session: str = Header(default=""), x_forwarded_for: str = Header(default="")):
    s = _session(x_session)
    d = intent.draft(body.text[:500], visitor=x_forwarded_for.split(",")[0].strip() or x_session)
    s["spec"] = d["spec"]
    p = rc.plan(s["cluster"], d["spec"])
    _log(s, "operator", f"drafted {d['spec']['name']} from text ({d['source']['used']})")
    return dict(draft=d, plan=rc.public(p))


class SpecBody(BaseModel):
    spec: dict


@app.post("/api/plan")
def plan(body: SpecBody, x_session: str = Header(default="")):
    return rc.public(rc.plan(_session(x_session)["cluster"], body.spec))


class Approve(BaseModel):
    spec: dict
    approver: str


@app.post("/api/apply")
def apply(body: Approve, x_session: str = Header(default="")):
    s = _session(x_session)
    if not body.approver.strip():
        raise HTTPException(409, "blocked: an approver is required")
    p = rc.plan(s["cluster"], body.spec)
    if not p["ok"]:
        raise HTTPException(409, f"blocked: {p['code']}: {p['reason']}")
    rc.commit(s["cluster"], p)
    _log(s, body.approver.strip(), f"applied {p['spec']['name']} rev {p['rev']} ({p['gpus']} GPUs on {p['resolved']['gpuType']})")
    return dict(plan=rc.public(p), view=_view(s))


@app.post("/api/scenario/{kind}")
def scenario(kind: str, seed: int = 0, x_session: str = Header(default="")):
    if kind not in scenarios.KINDS:
        raise HTTPException(404, "unknown scenario")
    s = _session(x_session)
    r = scenarios.run(kind, seed)
    s.update(cluster=r["cluster"], spec=r["spec"], diagnosis=r["diagnosis"])
    _log(s, "operator", f"scenario {kind}: diagnosed as {r['diagnosis']['cause']}")
    if r["node_loss"]:
        _log(s, "operator", f"node {r['node_loss']['node']} Xid 79, reconciled")
    return dict(kind=kind, spec=r["spec"], diagnosis=r["diagnosis"], events=(r["node_loss"] or {}).get("events", []), view=_view(s))


@app.post("/api/narrate")
def do_narrate(x_session: str = Header(default=""), x_forwarded_for: str = Header(default="")):
    s = _session(x_session)
    if not s["diagnosis"]:
        raise HTTPException(409, "run a scenario first")
    return narrate.narrate(s["spec"], s["diagnosis"], visitor=x_forwarded_for.split(",")[0].strip() or x_session)


class Fix(BaseModel):
    option: int
    approver: str


@app.post("/api/fix")
def fix(body: Fix, x_session: str = Header(default="")):
    s = _session(x_session)
    d = s["diagnosis"]
    if not d or not 0 <= body.option < len(d["options"]):
        raise HTTPException(409, "no such option: run a scenario first")
    if not body.approver.strip():
        raise HTTPException(409, "blocked: an approver is required")
    spec = {**s["spec"], **d["options"][body.option]["patch"]}
    p = rc.plan(s["cluster"], spec)
    if not p["ok"]:
        raise HTTPException(409, f"blocked: {p['reason']}")
    rc.commit(s["cluster"], p)
    s["spec"], s["diagnosis"] = p["spec"], None
    _log(s, body.approver.strip(), f"applied fix {d['options'][body.option]['patch']} to {p['spec']['name']} rev {p['rev']}")
    return dict(plan=rc.public(p), view=_view(s))


@app.get("/api/audit")
def audit(x_session: str = Header(default="")):
    return _session(x_session)["audit"]


@app.get("/api/eval")
def eval_report():
    if not _eval_cache:
        t0 = time.monotonic()
        _eval_cache.update(evaluate.run(), seconds=round(time.monotonic() - t0, 2))
    return _eval_cache


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
