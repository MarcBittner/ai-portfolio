from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from authz_review import __version__, llm
from authz_review.agent import SEV_ORDER, Run
from authz_review.engine import check
from authz_review.evaluate import evaluate
from authz_review.guard import Blocked, Guard, Scope
from authz_review.target import GROUND_TRUTH, LEVEL, NAMESPACE, PERSONAS, SCHEMA, build_store

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="authorization-policy-reviewer", version=__version__)
RUNS: dict[str, Run] = {}
STORE = build_store()
_eval_cache: dict = {}


class RunReq(BaseModel):
    mode: str = "verify"
    delay: float = 0.08


class ProbeReq(BaseModel):
    namespace: str = NAMESPACE
    op: str = "check"


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _get(rid: str) -> Run:
    if rid not in RUNS:
        raise HTTPException(404, "unknown run")
    return RUNS[rid]


@app.get("/health")
def health():
    return {"ok": True, "version": __version__, "gateway": bool(llm.gateway_url())}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/target")
def target_info():
    s = Scope()
    return {
        "namespace": NAMESPACE,
        "schema": SCHEMA,
        "relationships": len(STORE.tuples),
        "scope": {"namespaces": list(s.namespaces), "ops": list(s.ops), "max_checks": s.max_checks},
        "personas": [{"subject": k, **v} for k, v in PERSONAS.items()],
        "seeded": len(GROUND_TRUTH),
    }


@app.post("/api/runs")
def start(req: RunReq, request: Request):
    if req.mode not in ("verify", "naive"):
        raise HTTPException(400, "mode must be verify or naive")
    while len(RUNS) >= 30:
        RUNS.pop(next(iter(RUNS)))
    run = Run(mode=req.mode, delay=max(0.0, min(req.delay, 0.5)), visitor=_visitor(request))
    RUNS[run.id] = run
    run.start()
    return {"id": run.id}


@app.get("/api/runs/{rid}")
def poll(rid: str, after: int = 0):
    run = _get(rid)
    findings = sorted(run.board.findings(), key=lambda f: (SEV_ORDER[f["severity"]], f["id"]))
    return {
        "id": rid,
        "status": run.status,
        "mode": run.mode,
        "events": run.events[after:],
        "stats": run.stats(),
        "findings": findings,
    }


@app.post("/api/runs/{rid}/kill")
def kill(rid: str):
    _get(rid).kill()
    return {"id": rid, "kill": True}


@app.post("/api/runs/{rid}/summary")
def summary(rid: str):
    run = _get(rid)
    if run.status == "running":
        raise HTTPException(409, "run still in progress")
    return run.executive_summary()


@app.post("/api/runs/{rid}/findings/{fid}/explain")
def explain(rid: str, fid: str, request: Request):
    f = next((x for x in _get(rid).board.findings() if x["id"] == fid), None)
    if not f:
        raise HTTPException(404, "unknown finding")
    fallback = f"{f['why']} Proposed change:\n{f['patch']['text'] if f['patch'] else 'none'}"
    ev = f["evidence"][-1] if f["evidence"] else {"query": "", "result": ""}
    prompt = (
        f"In two sentences tell an engineer why this authorization issue matters and what the fix does. "
        f"Issue: {f['title']}. Proof: {ev['query']} -> {ev['result']}."
    )
    return llm.chat("You are a careful authorization reviewer.", prompt, fallback, _visitor(request))


@app.post("/api/probe")
def probe(req: ProbeReq):
    """Manual call through the same guard the agent uses (the out-of-scope demo)."""
    try:
        Guard(Scope()).allow(req.namespace, req.op)
    except Blocked as b:
        return {"allowed": False, "reason": b.reason}
    return {"allowed": True, "reason": "in scope"}


@app.get("/api/check")
def api_check(resource: str, permission: str, subject: str, at: int = 0):
    """Replay endpoint: every finding's evidence line can be re-run here."""
    try:
        res = check(STORE, resource, permission, subject, at)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {
        "resource": resource,
        "permission": permission,
        "subject": subject,
        "at_day": at,
        "result": "ALLOWED" if res.allowed else "DENIED",
        "proof": res.proof,
        "cycle": res.cycle,
        "known_permission": permission in LEVEL,
    }


@app.get("/api/eval")
def eval_table():
    if "r" not in _eval_cache:
        t = time.monotonic()
        _eval_cache["r"] = evaluate()
        _eval_cache["r"]["seconds"] = round(time.monotonic() - t, 2)
    return _eval_cache["r"]
