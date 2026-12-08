from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from gateway_appsec import __version__, llm
from gateway_appsec.agent import ALL_WORKERS, Run
from gateway_appsec.evaluate import evaluate
from gateway_appsec.guard import Blocked, Guard, Scope
from gateway_appsec.kb import SEV_ORDER
from gateway_appsec.sample_gw import HOST, SampleGateway
from gateway_appsec.truth import DECOYS, GROUND_TRUTH

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="gateway-appsec-review-agent", version=__version__)
RUNS: dict[str, Run] = {}
_eval_cache: dict = {}
REPLAY = SampleGateway()


class RunReq(BaseModel):
    mode: str = "verify"
    delay: float = 0.03


class ProbeReq(BaseModel):
    kind: str = "http"
    host: str = HOST
    path: str = "/"
    method: str = "GET"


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
    return {"host": HOST, "scope": {"hosts": list(s.hosts), "deny_prefixes": list(s.deny_prefixes),
                                    "file_root": s.file_root, "max_requests": s.max_requests},
            "seeded": len(GROUND_TRUTH), "decoys": len(DECOYS), "workers": list(ALL_WORKERS)}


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
    findings = sorted(run.board.findings(), key=lambda f: (SEV_ORDER[f["severity"]], -f["cvss"], f["id"]))
    return {"id": rid, "status": run.status, "mode": run.mode, "events": run.events[after:], "stats": run.stats(),
            "findings": [{**f, "poc": run.poc(f)} for f in findings], "authz": run.authz_stats}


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


@app.get("/api/runs/{rid}/report.md")
def report(rid: str):
    run = _get(rid)
    if run.status == "running":
        raise HTTPException(409, "run still in progress")
    return PlainTextResponse(run.report_markdown(), media_type="text/markdown")


@app.get("/api/runs/{rid}/authz-tests.py")
def authz_tests(rid: str):
    return PlainTextResponse(_get(rid).authz_tests, media_type="text/x-python")


@app.post("/api/runs/{rid}/findings/{fid}/explain")
def explain(rid: str, fid: str, request: Request):
    f = next((x for x in _get(rid).board.findings() if x["id"] == fid), None)
    if not f:
        raise HTTPException(404, "unknown finding")
    fallback = f"{f['why']} {f['fix']}"
    prompt = (f"In two sentences tell a developer why this is a {f['severity']} issue and how to fix it. "
              f"Issue: {f['title']} at {f['loc']}. Evidence: {f['evidence'][0]['snippet'][:160]}. Fix: {f['fix']}")
    return llm.chat("You are a careful application-security reviewer.", prompt, fallback, _visitor(request), max_tokens=110)


@app.post("/api/probe")
def probe(req: ProbeReq):
    g = Guard(Scope())
    try:
        if req.kind == "file":
            g.check_file(req.path)
            return {"allowed": True, "body": "inside the sample repository"}
        g.check(req.host, req.path, req.method.upper())
    except Blocked as b:
        return {"allowed": False, "reason": b.reason}
    r = SampleGateway().handle(req.host, req.method.upper(), req.path)
    return {"allowed": True, "status": r.status, "body": r.body[:120]}


@app.get("/api/eval")
def eval_table():
    if "r" not in _eval_cache:
        t = time.monotonic()
        _eval_cache["r"] = evaluate()
        _eval_cache["r"]["seconds"] = round(time.monotonic() - t, 2)
    return _eval_cache["r"]


@app.api_route("/target/{path:path}", methods=["GET", "POST"])
async def target(path: str, request: Request):
    try:
        body = json.loads(await request.body() or b"{}")
    except ValueError:
        body = {}
    r = REPLAY.handle(HOST, request.method, "/" + path, dict(request.headers), dict(request.query_params), body)
    return PlainTextResponse(r.body, status_code=r.status, media_type="application/json")
