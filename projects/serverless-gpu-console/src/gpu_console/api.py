from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import advisor, evaluate
from .sim import Config, simulate
from .store import KEYS, Forbidden, Invalid, Store

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="serverless-gpu-console", version="0.1.0")
store = Store()
stats = {"advice": 0, "model_picks": 0, "code_picks": 0, "rationale_dropped": 0}
_eval_cache: dict = {}


def ident(x_api_key: str = Header(default="demo-admin-a")):
    if x_api_key not in KEYS:
        raise HTTPException(401, "unknown api key")
    return (*KEYS[x_api_key], x_api_key)


def own(eid: str, who=Depends(ident)):
    try:
        return store.get(who, eid)
    except KeyError:
        raise HTTPException(404, "endpoint not found") from None


@app.exception_handler(Forbidden)
async def _forbidden(_: Request, e: Forbidden):
    return JSONResponse({"detail": str(e)}, status_code=403)


@app.exception_handler(Invalid)
async def _invalid(_: Request, e: Invalid):
    return JSONResponse({"detail": str(e)}, status_code=422)


class DeployIn(BaseModel):
    template: str
    name: str = Field(min_length=1, max_length=40)
    note: str = Field(default="", max_length=300)


class ConfigIn(BaseModel):
    workers_min: int
    workers_max: int
    idle_timeout_s: int


class RunIn(BaseModel):
    input: dict = Field(default_factory=dict)
    gap_s: float | None = Field(default=None, ge=0, le=3600)


class ApplyIn(BaseModel):
    candidate: str | None = None


def view(ep) -> dict:
    res = simulate(ep.trace, ep.config, ep.tpl)
    return {
        "id": ep.id, "name": ep.name, "template": ep.template, "title": ep.tpl.title,
        "gpu": ep.tpl.gpu, "note": ep.note, "config": ep.config.__dict__,
        "slo_p95_s": ep.tpl.slo_p95_s, "cold_start_s": ep.tpl.cold_start_s,
        "price_per_s": ep.tpl.price_per_s, "summary": res.summary(),
        "can_undo": bool(ep.history),
        "timeline": [{"t": j.arrival, "cold": j.cold, "total": round(j.total_s, 1)}
                     for j in res.jobs[-240:]],
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/me")
def me(who=Depends(ident)):
    return {"tenant": who[0], "role": who[1], "key": who[2]}


@app.get("/api/endpoints")
def list_endpoints(who=Depends(ident)):
    return [view(e) for e in store.endpoints.values() if e.tenant == who[0]]


@app.post("/api/endpoints", status_code=201)
def deploy(body: DeployIn, who=Depends(ident)):
    if who[1] != "admin":
        raise Forbidden("viewer keys cannot deploy")
    ep = store.add(who[0], body.name, body.template, body.note)
    return view(ep)


@app.get("/api/endpoints/{eid}")
def get_endpoint(ep=Depends(own)):
    return view(ep)


@app.put("/api/endpoints/{eid}/config")
def put_config(body: ConfigIn, ep=Depends(own), who=Depends(ident)):
    store.set_config(who, ep, Config(**body.model_dump()), "manual", who[2])
    return view(ep)


@app.post("/api/endpoints/{eid}/undo")
def undo(ep=Depends(own), who=Depends(ident)):
    store.undo(who, ep)
    return view(ep)


@app.post("/v2/{eid}/runsync")
def runsync(body: RunIn, ep=Depends(own)):
    if body.gap_s is None:
        prev = simulate(ep.trace, ep.config, ep.tpl).jobs
        arrival = max((j.arrival + j.total_s for j in prev), default=0.0) + 1.0
    else:
        arrival = max((a for a, _ in ep.trace), default=0.0) + body.gap_s
    ex = round(ep.tpl.exec_s, 2)
    ep.trace.append((arrival, ex))
    res = simulate(ep.trace, ep.config, ep.tpl)
    job = next(j for j in res.jobs if j.arrival == arrival and j.exec_s == ex)
    digest = hashlib.sha256(repr(sorted(body.input.items())).encode()).hexdigest()[:12]
    out = {"image-gen": {"image_url": f"synthetic://img/{digest}.png"},
           "chat-llm": {"text": f"(synthetic reply {digest})"},
           "speech-to-text": {"transcript": f"(synthetic transcript {digest})"}}[ep.template]
    return {"id": f"sync-{uuid.uuid4().hex[:8]}", "status": "COMPLETED",
            "delayTime": round(job.delay_s * 1000), "executionTime": round(job.exec_s * 1000),
            "coldStart": job.cold, "output": out, "endpoint": view(ep)}


@app.post("/api/endpoints/{eid}/advise")
def advise(request: Request, ep=Depends(own), who=Depends(ident)):
    visitor = request.client.host if request.client else ""
    adv = advisor.advise(ep.trace, ep.config, ep.tpl, ep.note, visitor)
    stats["advice"] += 1
    stats["model_picks" if adv.source == "model" else "code_picks"] += 1
    stats["rationale_dropped"] += any("replaced" in n for n in adv.notes)
    pid = uuid.uuid4().hex[:8]
    prop = {"id": pid, "endpoint": ep.id, "tenant": ep.tenant, "status": "pending",
            "advice": adv.as_dict()}
    store.proposals[pid] = prop
    store.log(ep.tenant, who[2], "advise", ep, "ai-advisor", None, None,
              {"proposal": pid, "pick": adv.pick, "answered_by": adv.source,
               "tier": adv.tier})
    return prop


def _proposal(pid: str, who) -> dict:
    p = store.proposals.get(pid)
    if p is None or p["tenant"] != who[0]:
        raise HTTPException(404, "proposal not found")
    return p


@app.post("/api/proposals/{pid}/apply")
def apply(pid: str, body: ApplyIn | None = None, who=Depends(ident)):
    p = _proposal(pid, who)
    if p["status"] != "pending":
        raise Invalid(f"proposal already {p['status']}")
    letter = (body.candidate if body and body.candidate else p["advice"]["pick"])
    cand = next((c for c in p["advice"]["candidates"] if c["id"] == letter), None)
    if cand is None:
        raise Invalid("no such candidate")
    ep = store.get(who, p["endpoint"])
    store.set_config(who, ep, Config(**cand["config"]), "ai-advisor", who[2],
                     {"proposal": pid, "candidate": letter, "evidence": cand["result"]})
    p["status"] = "applied"
    return view(ep)


@app.post("/api/proposals/{pid}/reject")
def reject(pid: str, who=Depends(ident)):
    p = _proposal(pid, who)
    if who[1] != "admin":
        raise Forbidden("viewer keys cannot change settings")
    if p["status"] != "pending":
        raise Invalid(f"proposal already {p['status']}")
    p["status"] = "rejected"
    ep = store.get(who, p["endpoint"])
    store.log(ep.tenant, who[2], "reject", ep, "ai-advisor", None, None, {"proposal": pid})
    return {"status": "rejected"}


@app.get("/api/audit")
def audit(who=Depends(ident)):
    return [e for e in store.audit if e["tenant"] == who[0]][-60:][::-1]


@app.get("/api/stats")
def get_stats():
    return stats


@app.post("/api/reset")
def reset(who=Depends(ident)):
    if who[1] != "admin":
        raise Forbidden("viewer keys cannot reset")
    store.reset()
    return {"status": "reset"}


@app.get("/api/eval")
def get_eval():
    if "r" not in _eval_cache:
        _eval_cache["r"] = evaluate.run()
    return _eval_cache["r"]


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
