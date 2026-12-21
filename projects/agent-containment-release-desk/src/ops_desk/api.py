from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import gate, llm, metrics, workflows

app = FastAPI(title="agent-containment-release-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class ReleaseReq(BaseModel):
    inject_regression: bool = False


class CaseReq(BaseModel):
    use_llm: bool = False


class DecideReq(BaseModel):
    approve: bool


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/overview")
def overview() -> dict[str, Any]:
    return metrics.overview()


@app.get("/api/journeys")
def journeys() -> list[dict]:
    return metrics.journeys()


@app.get("/api/cases")
def cases(journey: str = "", channel: str = "", outcome: str = "", reason: str = "") -> list[dict]:
    return metrics.cases(journey, channel, outcome, reason)


@app.get("/api/changes")
def changes() -> dict[str, Any]:
    return {"changes": gate.CHANGES, "live": gate.LIVE["version"], "log": gate.LOG[-10:]}


@app.get("/api/changes/{cid}")
def change(cid: str) -> dict[str, Any]:
    if cid not in gate.BY_ID:
        raise HTTPException(404, f"unknown change {cid}")
    return gate.evaluate(cid)


@app.post("/api/changes/{cid}/release")
def release(cid: str, req: ReleaseReq) -> dict[str, Any]:
    if cid not in gate.BY_ID:
        raise HTTPException(404, f"unknown change {cid}")
    r = gate.simulate_release(cid, req.inject_regression)
    if not r["ok"]:
        raise HTTPException(409, r["error"])
    return r


@app.get("/api/workflows")
def wf() -> dict[str, Any]:
    return {"processes": workflows.framework(), "cases": [{"id": c[0], "kind": c[1], "text": c[2]} for c in workflows.CASES], "results": workflows.before_after()}


@app.post("/api/cases/{cid}/run")
def run_case(cid: str, req: CaseReq, request: Request) -> dict[str, Any]:
    if cid not in workflows.CASE_BY_ID:
        raise HTTPException(404, f"unknown case {cid}")
    return workflows.run_case(cid, req.use_llm, _visitor(request))


@app.post("/api/cases/{cid}/decide")
def decide(cid: str, req: DecideReq) -> dict[str, Any]:
    r = workflows.decide(cid, req.approve)
    if not r["ok"]:
        raise HTTPException(409, r["error"])
    return r


@app.post("/api/reset")
def reset() -> dict[str, bool]:
    gate.reset()
    workflows.reset()
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
