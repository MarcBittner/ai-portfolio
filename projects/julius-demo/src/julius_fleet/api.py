from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from julius_fleet import __version__, metrics, sim
from julius_fleet.sim import Cluster

STATIC = Path(__file__).parent / "static"
MAX_CLUSTERS = 200
app = FastAPI(title="julius-demo", version=__version__)
CLUSTERS: OrderedDict[str, Cluster] = OrderedDict()


def cluster(key: str) -> Cluster:
    key = (key or "default")[:64]
    if key not in CLUSTERS:
        CLUSTERS[key] = Cluster()
        while len(CLUSTERS) > MAX_CLUSTERS:
            CLUSTERS.popitem(last=False)
    CLUSTERS.move_to_end(key)
    return CLUSTERS[key]


class StartReq(BaseModel):
    tenant: str = "tenant-a"
    cls: str = "python-slim"


class AdvanceReq(BaseModel):
    seconds: int = 60


class IsolationReq(BaseModel):
    enabled: bool


class ProbeReq(BaseModel):
    tenant: str
    dest: str


class ConfigReq(BaseModel):
    pool_target: int | None = None
    spot: bool | None = None
    rightsize: bool | None = None


def view(c: Cluster) -> dict:
    hosts = []
    for h, v in c.hosts.items():
        hosts.append({
            "id": h, "zone": v["zone"], "gpu": v["gpu"], "healthy": v["healthy"],
            "running": c._running(h), "slots": sim.SLOTS_PER_HOST, "free": c._free(h),
            "warm": dict(c.warm[h]),
            "warming": sum(1 for _, ph, _c in c.pending if ph == h),
            "by_tenant": {t: sum(1 for s in c.sessions.values()
                                 if s["host"] == h and s["tenant"] == t) for t in sim.TENANTS},
        })
    recent = sorted(c.sessions.values(), key=lambda s: -s["started_at"])[:8]
    return {
        "now_ms": c.now,
        "banner": None if c.user_actions else {
            "id": "wp-004",
            "text": "pre-run example (wp-004): this fleet was driven through a scripted run before "
                    "you opened the page. Your first button press adds to it; Reset restores it.",
        },
        "narration": c.last_narration,
        "actions": c.user_actions,
        "hosts": hosts,
        "counts": c.counts(),
        "recent": recent,
        "config": {
            "pool_target": c.pool_target, "gpu_target": sim.GPU_TARGET, "spot": c.spot,
            "rightsize": c.rightsize, "isolation": c.isolation,
        },
        "constants": {
            "warm_ms": sim.WARM_MS, "claim_ms": sim.CLAIM_MS, "attach_ms": sim.ATTACH_MS,
            "cold": {k: dict(v, total=sum(v.values())) for k, v in sim.CLASSES.items()},
            "hosts": len(c.hosts), "tenants": sim.TENANTS, "reaper_idle_s": sim.REAPER_IDLE_S,
            "slots_per_host": sim.SLOTS_PER_HOST, "boot_lanes": sim.BOOT_LANES,
            "limit_burst": sim.LIMIT_BURST, "limit_refill_per_s": sim.LIMIT_REFILL_PER_S,
        },
    }


def touched(c: Cluster) -> None:
    c.user_actions += 1


@app.get("/health")
def health() -> dict:
    return {"ok": True, "status": "ok", "version": __version__}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(x_cluster: str = Header(default="default")) -> dict:
    return view(cluster(x_cluster))


@app.post("/api/reset")
def reset(x_cluster: str = Header(default="default")) -> dict:
    c = cluster(x_cluster)
    c.reset()
    return view(c)


@app.post("/api/start")
def start(req: StartReq, x_cluster: str = Header(default="default")) -> dict:
    c = cluster(x_cluster)
    try:
        r = c.start(req.tenant, req.cls)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    touched(c)
    if r["ok"]:
        s = r["session"]
        c.last_narration = (
            f"{s['id']} for {s['tenant']} started on {s['host']} from the "
            f"{s['from']} path in {metrics._fmt(s['start_ms'])}."
        )
    else:
        c.last_narration = f"Start for {req.tenant} refused: {r['reason']}."
    return {"result": r, "state": view(c)}


@app.post("/api/advance")
def advance(req: AdvanceReq, x_cluster: str = Header(default="default")) -> dict:
    c = cluster(x_cluster)
    seconds = max(1, min(7200, req.seconds))
    r = c.advance(seconds)
    touched(c)
    c.last_narration = (
        f"Clock advanced {seconds} s. The idle reaper removed {r['reaped']} sessions that had been "
        f"idle {sim.REAPER_IDLE_S // 60} min or more; warm pools were refilled to target."
    )
    return {"result": r, "state": view(c)}


@app.post("/api/scenario/{name}")
def scenario(name: str, x_cluster: str = Header(default="default")) -> dict:
    c = cluster(x_cluster)
    try:
        text = metrics.run_scenario(c, name)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    touched(c)
    return {"narration": text, "state": view(c)}


@app.post("/api/host/{host}/{action}")
def host_action(host: str, action: str, x_cluster: str = Header(default="default")) -> dict:
    c = cluster(x_cluster)
    try:
        if action == "fail":
            r = c.fail_host(host)
            c.last_narration = (
                f"Host {host} failed: {r['moved']} sessions rescheduled, {r['lost']} lost."
            )
        elif action == "recover":
            c.recover_host(host)
            c.last_narration = f"Host {host} rejoined; pools are refilling."
            r = {}
        else:
            raise HTTPException(404, f"unknown action {action}")
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    touched(c)
    return {"result": r, "state": view(c)}


@app.post("/api/config")
def config(req: ConfigReq, x_cluster: str = Header(default="default")) -> dict:
    c = cluster(x_cluster)
    c.configure(req.pool_target, req.spot, req.rightsize)
    touched(c)
    return view(c)


@app.get("/api/isolation")
def isolation(x_cluster: str = Header(default="default")) -> dict:
    c = cluster(x_cluster)
    return {
        "enabled": c.isolation,
        "tenants": sim.TENANTS,
        "matrix": c.matrix(),
        "leaks": sum(1 for m in c.matrix() if m["state"] == "leak"),
        "policies": metrics.policy_summary(c),
    }


@app.post("/api/isolation")
def set_isolation(req: IsolationReq, x_cluster: str = Header(default="default")) -> dict:
    c = cluster(x_cluster)
    c.set_isolation(req.enabled)
    touched(c)
    return isolation(x_cluster)


@app.post("/api/probe")
def probe(req: ProbeReq, x_cluster: str = Header(default="default")) -> dict:
    c = cluster(x_cluster)
    try:
        r = c.probe(req.tenant, req.dest)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    touched(c)
    return {"tenant": req.tenant, "dest": req.dest, **r}


@app.get("/api/ops")
def ops(tenant: str | None = None, decision: str | None = None, limit: int = 60,
        x_cluster: str = Header(default="default")) -> dict:
    c = cluster(x_cluster)
    return {
        "now_ms": c.now,
        "slo": metrics.slo(c),
        "cost": metrics.cost(c),
        "rate_limits": metrics.rate_limits(c),
        "audit": metrics.audit_view(c, tenant, decision, max(1, min(limit, 500))),
        "config": view(c)["config"],
        "narration": c.last_narration,
    }


@app.get("/api/export")
def export(x_cluster: str = Header(default="default")) -> dict:
    return metrics.export(cluster(x_cluster))
