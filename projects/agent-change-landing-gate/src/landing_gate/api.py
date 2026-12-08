from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import changes, dora, llm, pipeline, sbom
from .evaluate import run as run_eval
from .repo import AGENTS, BASE, BASE_SHA

app = FastAPI(title="agent-change-landing-gate", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class RunReq(BaseModel):
    use_llm: bool = False


class VerifyReq(BaseModel):
    id: str
    target: str
    tamper: bool = False


class DoraReq(BaseModel):
    reviewer_miss: float = 0.2
    capacity: float = 4.4


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/queue")
def queue() -> dict[str, Any]:
    return {"base": BASE_SHA, "files": sorted(BASE), "agents": AGENTS,
            "changes": [{"id": c["id"], "agent": c["agent"], "title": c["title"]} for c in changes.SAMPLES]}


@app.post("/api/changes/{cid}/run")
def run_change(cid: str, req: RunReq, request: Request) -> dict[str, Any]:
    c = changes.get(cid)
    if not c:
        raise HTTPException(404, f"unknown change {cid}")
    return pipeline.run(c, changes.tree_of(c), _visitor(request), req.use_llm)


@app.post("/api/verify")
def verify(req: VerifyReq, request: Request) -> dict[str, Any]:
    c = changes.get(req.id)
    if not c:
        raise HTTPException(404, f"unknown change {req.id}")
    r = pipeline.run(c, changes.tree_of(c), _visitor(request), False)
    a = r["attestations"].get(req.target)
    if not a:
        raise HTTPException(409, "no attestation: the change was blocked before signing, or this target did not change")
    comps = [dict(x) for x in r["sbom"][req.target]["components"]]
    if req.tamper:
        comps[0]["version"] = "9.9.9"
    return {"attestation": a["attestation"], "verify": sbom.verify(a["attestation"], comps), "tampered": req.tamper}


@app.get("/api/eval")
def evaluation() -> dict[str, Any]:
    return run_eval()


@app.post("/api/dora")
def dora_view(req: DoraReq) -> dict[str, Any]:
    ev = run_eval()["per_class"]["BLOCK"]
    return dora.simulate(min(max(req.reviewer_miss, 0.0), 0.6), min(max(req.capacity, 1.0), 12.0), ev["ok"] / ev["n"])


@app.get("/api/traces")
def traces() -> dict[str, Any]:
    return pipeline.trace_summary()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
