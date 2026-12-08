from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from access_gov import __version__, llm
from access_gov.agent import ALL_DETECTORS, Run
from access_gov.directory import APPS, OUT_OF_SCOPE_APPS, TENANT
from access_gov.evaluate import evaluate
from access_gov.gate import GateError
from access_gov.guard import Blocked, Guard, Scope
from access_gov.kb import SEV_ORDER
from access_gov.truth import DECOYS, GROUND_TRUTH

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="access-governance-agent", version=__version__)
RUNS: dict[str, Run] = {}
_eval_cache: dict = {}


class RunReq(BaseModel):
    mode: str = "verify"
    delay: float = 0.03


class ProbeReq(BaseModel):
    tool: str = "list_grants"
    app: str | None = None
    tenant: str | None = None


class DecideReq(BaseModel):
    reviewer: str
    choice: str
    reason: str = ""
    ack: bool = False


@app.exception_handler(GateError)
def _gate_error(_, e: GateError):
    return JSONResponse({"detail": e.reason}, status_code=e.status)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _get(rid: str) -> Run:
    if rid not in RUNS:
        raise HTTPException(404, "unknown run")
    return RUNS[rid]


def _done(rid: str) -> Run:
    run = _get(rid)
    if run.status == "running" or not run.campaign:
        raise HTTPException(409, "run not finished")
    return run


@app.get("/health")
def health():
    return {"ok": True, "version": __version__, "gateway": bool(llm.gateway_url())}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/target")
def target_info():
    s = Scope()
    return {"tenant": TENANT, "scope": {"apps": list(s.apps), "tools": list(s.tools), "max_calls": s.max_calls},
            "out_of_scope": list(OUT_OF_SCOPE_APPS), "seeded": len(GROUND_TRUTH), "decoys": len(DECOYS),
            "detectors": list(ALL_DETECTORS), "apps": list(APPS)}


@app.post("/api/runs")
def start(req: RunReq):
    if req.mode not in ("verify", "naive"):
        raise HTTPException(400, "mode must be verify or naive")
    while len(RUNS) >= 20:
        RUNS.pop(next(iter(RUNS)))
    run = Run(mode=req.mode, delay=max(0.0, min(req.delay, 0.3)))
    RUNS[run.id] = run
    run.start()
    return {"id": run.id}


def _finding_view(run: Run, f: dict) -> dict:
    item = run.campaign.items.get(f["id"]) if run.campaign else None
    p = run.gate.proposals.get(item["proposal"]) if item else None
    return {**{k: f[k] for k in ("id", "cls", "loc", "grant", "title", "status", "severity", "why", "verification", "evidence")},
            "reviewer": item["reviewer"] if item else None, "item_status": item["status"] if item else None, "proposal": p,
            "identity": run.grants[f["grant"]]["identity"], "role": run.grants[f["grant"]]["role"],
            "app": run.grants[f["grant"]]["app"]}


@app.get("/api/runs/{rid}")
def poll(rid: str, after: int = 0):
    run = _get(rid)
    fs = sorted(run.findings.values(), key=lambda f: (SEV_ORDER.get(f["severity"] or "low", 4), f["id"]))
    return {"id": rid, "status": run.status, "mode": run.mode, "events": run.events[after:], "stats": run.stats(),
            "findings": [_finding_view(run, f) for f in fs],
            "campaign": run.campaign.progress() if run.campaign else None}


@app.post("/api/runs/{rid}/kill")
def kill(rid: str):
    _get(rid).kill()
    return {"id": rid, "kill": True}


@app.post("/api/runs/{rid}/decide/{fid}")
def decide(rid: str, fid: str, req: DecideReq):
    run = _done(rid)
    run.campaign.decide(fid, req.reviewer, req.choice, req.reason, req.ack)
    return {"item": run.campaign.items[fid], "proposal": run.gate.proposals[run.campaign.items[fid]["proposal"]],
            "campaign": run.campaign.progress(), "chain_head": run.gate.audit.head()}


@app.get("/api/runs/{rid}/evidence.json")
def evidence(rid: str):
    return _done(rid).campaign.bundle()


@app.get("/api/runs/{rid}/evidence.md")
def evidence_md(rid: str):
    return PlainTextResponse(_done(rid).campaign.markdown(), media_type="text/markdown")


@app.post("/api/runs/{rid}/findings/{fid}/explain")
def explain(rid: str, fid: str, request: Request):
    run = _done(rid)
    f = run.findings.get(fid)
    if not f or f["status"] == "rejected":
        raise HTTPException(404, "unknown finding")
    p = run.gate.proposals[run.campaign.items[fid]["proposal"]]
    fallback = f"{f['why'].capitalize()}. Proposed: {p['text']}."
    prompt = (f"Two short sentences for a reviewer: why is this a {f['severity']} access risk, and is it safe to approve? "
              f"Finding: {f['title']}, identity {run.grants[f['grant']]['identity']}. Evidence: {f['verification']['reason']}. "
              f"Proposal: {p['text']}.")
    return llm.chat("You are a careful identity-security reviewer.", prompt, fallback, _visitor(request), max_tokens=60)


@app.post("/api/runs/{rid}/summary")
def summary(rid: str, request: Request):
    run = _done(rid)
    s = run.stats()
    counts: dict[str, int] = {}
    for f in run.reported():
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    line = ", ".join(f"{n} {k}" for k, n in sorted(counts.items(), key=lambda kv: SEV_ORDER[kv[0]]))
    fallback = (f"The review checked {len(run.grants)} grants across {len(APPS)} apps and rejected {s['rejected']} look-alikes. "
                f"{s['verified']} findings remain: {line}. Each has a proposed change waiting for a named reviewer.")
    return llm.chat("You write short executive summaries for an access review.",
                    f"Summarise in two sentences: {fallback}", fallback, _visitor(request), max_tokens=60)


@app.post("/api/probe")
def probe(req: ProbeReq):
    try:
        Guard(Scope()).check(req.tool, app=req.app, tenant=req.tenant)
    except Blocked as b:
        return {"allowed": False, "reason": b.reason}
    return {"allowed": True, "reason": "inside scope"}


@app.get("/api/eval")
def eval_table():
    if "r" not in _eval_cache:
        t = time.monotonic()
        _eval_cache["r"] = evaluate()
        _eval_cache["r"]["seconds"] = round(time.monotonic() - t, 2)
    return _eval_cache["r"]
