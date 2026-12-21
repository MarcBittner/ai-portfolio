from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import placement, standards, upgrade
from .model import CLUSTERS, COMPONENTS, PLANS, get_cluster, sample_requests
from .render import manifests

app = FastAPI(title="managed-service-fleet-desk")
STATIC = Path(__file__).parent / "static"


class Req(BaseModel):
    name: str
    team: str
    component: str
    plan: str
    version: str
    replicas: int
    cluster: str
    env: str = "prod"
    backups: bool = False
    tls: bool = False
    public: bool = False


class Adopt(BaseModel):
    adopt: list[str] = []


class Up(Adopt):
    cluster: str
    target: str


def _valid(r: Req) -> dict:
    d = r.model_dump()
    if d["component"] not in COMPONENTS or d["plan"] not in PLANS or not 1 <= d["replicas"] <= 9:
        raise HTTPException(422, "unknown component or plan, or replicas outside 1-9")
    try:
        get_cluster(d["cluster"])
    except KeyError:
        raise HTTPException(422, "unknown cluster") from None
    return d


def _fleet(adopt: list[str]) -> list[dict]:
    reqs = list(sample_requests().values())
    return [standards.apply_fixes(r, adopt) for r in reqs] if adopt else reqs


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/catalog")
def catalog():
    return {
        "components": {k: {"label": v["label"], "versions": v["versions"], "ha_min": v["ha_min"],
                           "operator": v["operator"], "k8s": v["k8s"]} for k, v in COMPONENTS.items()},
        "plans": {k: {"cpu": v[0], "gb": v[1], "storage_gb": v[2]} for k, v in PLANS.items()},
        "clusters": [{**c, "free_cpu": placement.headroom(c)[0], "free_gb": placement.headroom(c)[1],
                      "next": upgrade.next_minor(c["name"])} for c in CLUSTERS],
        "samples": sample_requests(),
        "standards": [{"id": s["id"], "name": s["name"], "fix": s["fix_text"]} for s in standards.STANDARDS],
    }


@app.post("/api/check")
def check(r: Req):
    d = _valid(r)
    return {"findings": standards.check(d), "price": placement.price(d), "suggested_cluster": placement.best_cluster(d)}


@app.post("/api/fix")
def fix(r: Req):
    d = standards.apply_fixes(_valid(r))
    return {"request": d, "findings": standards.check(d), "price": placement.price(d), "manifests": manifests(d)}


@app.post("/api/audit")
def audit(a: Adopt):
    return standards.audit(list(sample_requests().values()), a.adopt)


@app.post("/api/upgrade")
def plan_upgrade(u: Up):
    try:
        get_cluster(u.cluster)
    except KeyError:
        raise HTTPException(422, "unknown cluster") from None
    return upgrade.plan(u.cluster, u.target, _fleet(u.adopt))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
