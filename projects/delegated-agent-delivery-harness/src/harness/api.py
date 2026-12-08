from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import audit, evidence, llm, planner, runs, sandbox, standard
from .evaluate import run as run_eval

app = FastAPI(title="delegated-agent-delivery-harness", version="0.1.0")
STATIC = Path(__file__).parent / "static"
STORE = runs.Store()


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _run(rid: str) -> runs.Run:
    r = STORE.get(rid)
    if not r:
        raise HTTPException(404, "unknown run (the demo keeps recent runs in memory only)")
    return r


class StartReq(BaseModel):
    scenario: str
    developer: str | None = None
    use_llm: bool = False


class ResolveReq(BaseModel):
    approve: bool


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/setup")
def setup() -> dict[str, Any]:
    return {"scenarios": planner.SCENARIOS, "standard": standard.as_dict(), "context": sandbox.CONTEXT, "files": sorted(sandbox.FILES)}


@app.post("/api/runs")
def start(req: StartReq, request: Request) -> dict[str, Any]:
    sc = planner.SCENARIOS.get(req.scenario)
    developer = req.developer or (sc or {}).get("developer")
    if not sc or developer not in standard.DEVELOPERS:
        raise HTTPException(404, "unknown scenario or developer")
    plan = planner.plan(req.scenario, sc["task"], sc["docs"], req.use_llm, _visitor(request))
    run = STORE.add(runs.Run(req.scenario, developer, plan, sc.get("canary_errors", 0.2)))
    with run.lock:
        run.advance()
        return run.view()


@app.post("/api/runs/{rid}/resolve")
def resolve(rid: str, req: ResolveReq) -> dict[str, Any]:
    run = _run(rid)
    with run.lock:
        try:
            run.resolve(req.approve)
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        return run.view()


@app.post("/api/runs/{rid}/stop")
def stop(rid: str) -> dict[str, Any]:
    run = _run(rid)
    with run.lock:
        run.stop("operator")
        return run.view()


@app.get("/api/runs/{rid}/audit")
def check_audit(rid: str, tamper: bool = False) -> dict[str, Any]:
    log = [dict(e) for e in _run(rid).log]
    if tamper and len(log) > 1:
        log[1]["detail"] = "edited after the fact"
    return {"tampered": tamper, **audit.verify(log)}


@app.get("/api/evidence")
def pilot(randomised: bool = False) -> dict[str, Any]:
    return evidence.report(self_selected=not randomised)


@app.get("/api/flow")
def flow(speedup: float = 2.0, review_help: float = 1.0) -> dict[str, Any]:
    return evidence.flow(min(max(speedup, 1.0), 4.0), min(max(review_help, 1.0), 3.0))


@app.get("/api/eval")
def evaluation() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
