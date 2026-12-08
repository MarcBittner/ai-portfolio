from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from lifecycle import __version__, agent, evaluate, gate, narrate
from lifecycle import world as W

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 200
app = FastAPI(title="managed-cluster-lifecycle-controller", version=__version__)
SESSIONS: OrderedDict[str, W.World] = OrderedDict()
TENANTS = ["team-research", "team-evals"]


def world(sid: str) -> W.World:
    sid = (sid or "anon")[:40]
    if sid not in SESSIONS:
        SESSIONS[sid] = W.seeded()
        while len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    SESSIONS.move_to_end(sid)
    return SESSIONS[sid]


def _tenant(t: str) -> str:
    if t not in TENANTS:
        raise HTTPException(404, "unknown tenant")
    return t


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0]


class Ask(BaseModel):
    text: str = Field(min_length=3, max_length=300)
    use_model: bool = False


class Propose(BaseModel):
    requester: str = Field("human:you", max_length=40)
    kind: str = Field(pattern="^(upgrade|scale|delete)$")
    cluster: str = Field(max_length=40)
    version: str = Field("", max_length=8)
    pool: str = Field("", max_length=30)
    size: int = Field(0, ge=0, le=64)


class Decide(BaseModel):
    approver: str = Field(max_length=40)
    decision: str = Field(pattern="^(approve|reject)$")


class Apply(BaseModel):
    actor: str = Field("human:you", max_length=40)
    confirm: str = Field("", max_length=40)


class Fault(BaseModel):
    kind: str = Field(pattern="^(reserve_capacity|release_capacity|bootstrap_failure)$")
    cluster: str = Field("", max_length=40)


class Settle(BaseModel):
    ticks: int = Field(80, ge=1, le=80)


def _cluster_view(c: W.Cluster) -> dict:
    return {"name": c.name, "env": c.env, "version": c.version, "control_plane": c.cp_version, "phase": c.phase(),
            "condition": c.condition, "generation": c.generation, "observed_generation": c.observed,
            "protected": c.protected, "finalizers": c.finalizers, "hosts": c.hosts(),
            "pools": [{"name": p.name, "size": p.size, "min_ready": p.min_ready, "ready": p.ready(),
                       "nodes": [{"id": n.id, "version": n.version, "state": n.state} for n in p.nodes]}
                      for p in c.pools.values()]}


def _view(w: W.World, tenant: str) -> dict:
    cs = sorted((c for (t, _), c in w.clusters.items() if t == tenant), key=lambda c: c.name)
    return {"tenant": tenant, "tenants": TENANTS, "clusters": [_cluster_view(c) for c in cs],
            "fleet": {"total": W.FLEET_TOTAL, "used": w.used(), "reserved": w.reserved, "free": w.free(),
                      "tenant_hosts": w.tenant_hosts(tenant), "tenant_quota": W.TENANT_QUOTA},
            "invariant_violations": w.invariants(), "events": len(w.events),
            "proposals": [p for p in w.proposals.values() if p["tenant"] == tenant][-6:]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "sessions": len(SESSIONS)}


@app.get("/api/t/{tenant}/world")
def get_world(tenant: str, x_session: str = Header("")) -> dict:
    return _view(world(x_session), _tenant(tenant))


@app.get("/api/t/{tenant}/clusters/{name}")
def get_cluster(tenant: str, name: str, x_session: str = Header("")) -> dict:
    c = world(x_session).get(_tenant(tenant), name)
    if not c:
        raise HTTPException(404, "not found")
    return _cluster_view(c)


@app.get("/api/events")
def events(since: int = 0, x_session: str = Header("")) -> dict:
    w = world(x_session)
    return {"events": w.events[since:], "next": len(w.events)}


@app.post("/api/t/{tenant}/ask")
def ask(tenant: str, body: Ask, request: Request, x_session: str = Header("")) -> dict:
    w, tenant = world(x_session), _tenant(tenant)
    out = agent.handle(body.text, w, tenant)
    if body.use_model:
        out["model_opinion"] = agent.model_second_opinion(body.text, w, tenant, out["parsed"], _visitor(request))
        if out["proposal"] and out["proposal"]["plan"]:
            out["briefing"] = narrate.brief(out["proposal"], _visitor(request))
    return out


@app.post("/api/t/{tenant}/proposals")
def propose(tenant: str, body: Propose, x_session: str = Header("")) -> dict:
    w, tenant = world(x_session), _tenant(tenant)
    change = {"kind": body.kind, "cluster": body.cluster, "version": body.version, "pool": body.pool,
              "size": body.size}
    return gate.propose(w, tenant, body.requester, change)


@app.post("/api/t/{tenant}/proposals/{pid}/decide")
def decide(tenant: str, pid: str, body: Decide, x_session: str = Header("")) -> dict:
    return gate.decide(world(x_session), _tenant(tenant), pid, body.approver, body.decision)


@app.post("/api/t/{tenant}/proposals/{pid}/apply")
def apply(tenant: str, pid: str, body: Apply | None = None, x_session: str = Header("")) -> dict:
    body = body or Apply()
    return gate.apply(world(x_session), _tenant(tenant), pid, body.actor, body.confirm)


@app.post("/api/settle")
def settle(body: Settle | None = None, x_session: str = Header("")) -> dict:
    w = world(x_session)
    out = w.settle(body.ticks if body else 80)
    return {**out, "invariant_violations": w.invariants()}


@app.post("/api/tick")
def tick(x_session: str = Header("")) -> dict:
    w = world(x_session)
    return {"events": w.tick(), "invariant_violations": w.invariants()}


@app.post("/api/faults")
def faults(body: Fault, x_session: str = Header("")) -> dict:
    w = world(x_session)
    if body.kind == "reserve_capacity":
        w.reserved += max(w.free(), 0)
        w.emit(None, "fault.injected", "another consumer took every free host in the fleet", "warn")
    elif body.kind == "release_capacity":
        w.reserved = 0
        w.emit(None, "fault.cleared", "reserved hosts returned to the fleet")
    else:
        c = next((c for c in w.clusters.values() if c.name == body.cluster), None)
        if not c:
            raise HTTPException(404, "unknown cluster")
        w.faults[c.name] = 2
        w.emit(c, "fault.injected", "the next two node bootstraps will fail", "warn")
    return {"free": w.free(), "reserved": w.reserved}


@app.post("/api/reset")
def reset(x_session: str = Header("")) -> dict:
    SESSIONS[(x_session or "anon")[:40]] = W.seeded()
    return {"reset": True}


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.run()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
