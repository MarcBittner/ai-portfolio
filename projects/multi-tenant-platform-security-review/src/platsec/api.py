from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from platsec import __version__, llm
from platsec.agent import TARGET, Run
from platsec.evaluate import evaluate
from platsec.guard import Blocked, Guard, Scope
from platsec.kb import SEV_ORDER
from platsec.target import GROUND_TRUTH, HOST

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="multi-tenant-platform-security-review", version=__version__)
RUNS: dict[str, Run] = {}
_eval_cache: dict = {}


class RunReq(BaseModel):
    mode: str = "verify"
    delay: float = 0.08


class ProbeReq(BaseModel):
    host: str = HOST
    path: str = "/k8s/pods"
    method: str = "GET"


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"ok": True, "version": __version__, "gateway": bool(llm.gateway_url())}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/target")
def target_info():
    s = Scope()
    return {"host": HOST, "scope": {"hosts": list(s.hosts), "deny_prefixes": list(s.deny_prefixes),
                                    "max_requests": s.max_requests},
            "seeded": len(GROUND_TRUTH)}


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


def _get(rid: str) -> Run:
    if rid not in RUNS:
        raise HTTPException(404, "unknown run")
    return RUNS[rid]


@app.get("/api/runs/{rid}")
def poll(rid: str, after: int = 0):
    run = _get(rid)
    ev = run.events[after:]
    findings = sorted(run.board.findings(), key=lambda f: (SEV_ORDER[f["severity"]], f["id"]))
    return {"id": rid, "status": run.status, "mode": run.mode, "events": ev, "stats": run.stats(),
            "findings": findings}


@app.post("/api/runs/{rid}/kill")
def kill(rid: str):
    run = _get(rid)
    run.kill()
    return {"id": rid, "kill": True}


@app.post("/api/runs/{rid}/summary")
def summary(rid: str):
    run = _get(rid)
    if run.status == "running":
        raise HTTPException(409, "run still in progress")
    return run.executive_summary()


@app.get("/api/runs/{rid}/threatmodel")
def threat_model(rid: str):
    return _get(rid).threat_model()


@app.post("/api/runs/{rid}/threatmodel/narrate")
def narrate(rid: str):
    run = _get(rid)
    if run.status == "running":
        raise HTTPException(409, "run still in progress")
    return run.narrate_threat_model()


@app.post("/api/runs/{rid}/findings/{fid}/explain")
def explain(rid: str, fid: str, request: Request):
    run = _get(rid)
    f = next((x for x in run.board.findings() if x["id"] == fid), None)
    if not f:
        raise HTTPException(404, "unknown finding")
    fallback = f"{f['why']} {f['fix']} Suggested change: {f['patch']}"
    prompt = (f"Explain to a developer in three sentences why this is a {f['severity']} issue and how to "
              f"fix it. Issue: {f['title']} at {f['path']}. Evidence: {f['evidence'][-1]['snippet'][:200]}. "
              f"Fix: {f['fix']}")
    return llm.chat("You are a careful platform-security reviewer.", prompt, fallback, _visitor(request))


@app.post("/api/probe")
def probe(req: ProbeReq):
    """Manual request through the same guard the agent uses (used by the out-of-scope demo)."""
    g = Guard(Scope())
    try:
        g.check(req.host, req.path, req.method.upper())
    except Blocked as b:
        return {"allowed": False, "reason": b.reason}
    r = TARGET.handle(req.host, req.path, {"ns": "tenant-a"}, req.method.upper())
    return {"allowed": True, "status": r.status, "body": r.body[:120]}


@app.get("/api/eval")
def eval_table():
    if "r" not in _eval_cache:
        t = time.monotonic()
        _eval_cache["r"] = evaluate()
        _eval_cache["r"]["seconds"] = round(time.monotonic() - t, 2)
    return _eval_cache["r"]


@app.api_route("/target/{path:path}", methods=["GET", "POST"])
def target(path: str, request: Request):
    """The simulated control plane, so every finding's repro line can be replayed with curl."""
    r = TARGET.handle(HOST, "/" + path, dict(request.query_params), request.method)
    return PlainTextResponse(r.body, status_code=r.status, headers=r.headers)
