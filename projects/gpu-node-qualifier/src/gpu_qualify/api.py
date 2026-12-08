from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import llm
from .analyse import analyse_fleet
from .changes import MAX_OFFLINE_FRACTION, STORE
from .evaluate import run as run_eval
from .xid import parse, verdict

app = FastAPI(title="gpu-node-qualifier", version="0.1.0")
STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _finding(fid: str) -> dict[str, Any]:
    for f in analyse_fleet(STORE.fleet)["findings"]:
        if f["id"] == fid:
            return f
    raise HTTPException(404, f"unknown finding {fid}")


def offline_text(f: dict[str, Any]) -> str:
    where = f"GPU{f['gpu']} on {f['node']}" if f["gpu"] is not None else f["node"]
    return f"{f['class'].replace('_', ' ')} at {where}: {f['evidence'][0]}. Recommended: {f['fix']}"


def explain(f: dict[str, Any], visitor: str) -> dict[str, str]:
    base = offline_text(f)
    reply = llm.chat(
        "You are a GPU infrastructure engineer. In two short sentences, explain the fault to an on-call "
        "colleague and name the next step. Use only the evidence given; keep the node id and GPU number.",
        f"Node {f['node']}, class {f['class']}, GPU {f['gpu']}\nEvidence:\n"
        + "\n".join(f["evidence"][:4]),
        visitor,
        120,
    )
    if reply and f["node"] in reply.text and (f["gpu"] is None or str(f["gpu"]) in reply.text):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}


class AnalyzeReq(BaseModel):
    use_llm: bool = False


class ExplainReq(BaseModel):
    finding: str
    use_llm: bool = False


class ProposeReq(BaseModel):
    finding: str | None = None
    rack: str | None = None


class DecideReq(BaseModel):
    change: str
    approve: bool
    who: str = Field(default="on-call", max_length=40)


class ApplyReq(BaseModel):
    change: str


class XidReq(BaseModel):
    log: str = Field(max_length=8000)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/fleet")
def fleet() -> dict[str, Any]:
    return {
        "name": STORE.fleet["name"],
        "site": STORE.fleet["site"],
        "manifest": STORE.fleet["manifest"],
        "limit_pct": int(MAX_OFFLINE_FRACTION * 100),
        "nodes": [
            {
                "id": n["id"],
                "rack": n["rack"],
                "state": n["state"],
                "jobs": [j["id"] for j in n["jobs"]],
                "driver": n["image"]["driver"],
                "bmc_fw": n["image"]["bmc_fw"],
                "max_temp": max(g["temp_c"] for g in n["gpus"]),
                "dmesg": n["dmesg"],
            }
            for n in STORE.fleet["nodes"]
        ],
    }


@app.post("/api/analyze")
def analyze(req: AnalyzeReq, request: Request) -> dict[str, Any]:
    res = analyse_fleet(STORE.fleet)
    for f in res["findings"]:
        f["note"] = {"text": offline_text(f), "source": llm.source_label(None)}
    res["notes"] = [x for n in res["nodes"] for x in n["notes"]]
    if req.use_llm and llm.enabled() and res["findings"]:
        try:
            top = res["findings"][0]
            top["note"] = explain(top, _visitor(request))
        except llm.LimitReached:
            top["note"]["source"] = "offline rules (free model limit reached)"
    return res


@app.post("/api/explain")
def explain_ep(req: ExplainReq, request: Request) -> dict[str, Any]:
    f = _finding(req.finding)
    if not (req.use_llm and llm.enabled()):
        return {"text": offline_text(f), "source": llm.source_label(None)}
    try:
        return explain(f, _visitor(request))
    except llm.LimitReached:
        return {"text": offline_text(f), "source": "offline rules (free model limit reached)"}


@app.post("/api/propose")
def propose(req: ProposeReq) -> dict[str, Any]:
    if req.rack:
        ids = [n["id"] for n in STORE.fleet["nodes"] if n["rack"] == req.rack]
        if not ids:
            raise HTTPException(404, "unknown rack")
        return STORE.propose("drain", ids, f"drain all of rack {req.rack}")
    if not req.finding:
        raise HTTPException(422, "finding or rack required")
    f = _finding(req.finding)
    return STORE.propose(
        f["action"],
        [f["node"]],
        f"{f['action']} {f['node']}: {f['class'].replace('_', ' ')}",
        f["id"],
    )


@app.post("/api/decide")
def decide(req: DecideReq) -> dict[str, Any]:
    if req.change not in STORE.changes:
        raise HTTPException(404, "unknown change")
    try:
        return STORE.decide(req.change, req.approve, req.who)
    except ValueError as e:
        return JSONResponse({"detail": str(e)}, status_code=409)


@app.post("/api/apply")
def apply(req: ApplyReq) -> dict[str, Any]:
    if req.change not in STORE.changes:
        raise HTTPException(404, "unknown change")
    try:
        return STORE.apply(req.change)
    except PermissionError as e:
        return JSONResponse({"detail": str(e)}, status_code=403)


@app.get("/api/changes")
def changes() -> dict[str, Any]:
    return {"changes": list(STORE.changes.values()), "audit": STORE.audit}


@app.post("/api/reset")
def reset() -> dict[str, bool]:
    STORE.reset()
    return {"ok": True}


@app.post("/api/xid")
def xid(req: XidReq) -> dict[str, Any]:
    ev = parse(req.log)
    return {"events": ev, **verdict(ev)}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
