import copy
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from drainplan import __version__, drain, manifest, schedule, state
from drainplan.fleet import workloads

HERE = Path(__file__).parent
app = FastAPI(title="gpu-node-pool-drain-planner", version=__version__)


class Approve(BaseModel):
    canary: bool = False


class Drain(BaseModel):
    nodes: list[str]


class Preempt(BaseModel):
    region: str = "eu-west"


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "nodes": len(state.DESK.nodes)}


@app.get("/api/fleet")
def fleet() -> dict:
    nodes = state.DESK.nodes
    schedule.place(nodes, workloads())
    return {"metrics": schedule.metrics(nodes), "nodes": [n.public() for n in nodes]}


@app.get("/api/placement")
def placement() -> dict:
    res = schedule.compare(state.DESK.nodes, workloads())
    schedule.place(state.DESK.nodes, workloads())
    res["workloads"] = [{"id": w.id, "replicas": w.replicas, "gpus_per_replica": w.gpus_per_replica,
                         "min_vram_gb": w.min_vram, "spot_ok": w.spot_ok, "note": w.note,
                         "nodes": sorted({n.id for n in state.DESK.nodes if any(p.startswith(w.id + "-") for p in n.pods)})}
                        for w in workloads()]
    return res


@app.get("/api/manifest/{wid}")
def get_manifest(wid: str) -> dict:
    for w in workloads():
        if w.id == wid:
            return {"workload": wid, "yaml": manifest.deployment(w)}
    raise HTTPException(404, "unknown workload")


@app.post("/api/preempt")
def preempt(body: Preempt) -> dict:
    if body.region not in {n.region for n in state.DESK.nodes}:
        raise HTTPException(404, "unknown region")
    scratch = copy.deepcopy(state.DESK.nodes)
    return schedule.preempt(scratch, workloads(), body.region)


def _needs_maintenance() -> list[str]:
    ids: list[str] = []
    for f in state.DESK.findings():
        if f["id"] != "F-ROLL" and f["change"]["kubectl"].startswith("kubectl drain"):
            ids += [i for i in f["nodes"] if i not in ids]
    return ids


@app.get("/api/pdb")
def pdbs() -> dict:
    return {"pdbs": [drain.pdb(w) for w in workloads()]}


@app.post("/api/drain")
def drain_sim(body: Drain) -> dict:
    known = {n.id for n in state.DESK.nodes}
    bad = [i for i in body.nodes if i not in known]
    if bad or not body.nodes:
        raise HTTPException(404, f"unknown node {bad[0]}" if bad else "no nodes given")
    return drain.simulate(state.DESK.nodes, workloads(), body.nodes)


SCOPES = {"fixes": "nodes with an open audit finding", "h100": "the H100 on-demand pool", "onprem": "every on-prem rack"}


@app.get("/api/waves")
def waves(scope: str = "fixes") -> dict:
    if scope not in SCOPES:
        raise HTTPException(404, "unknown scope")
    nodes = state.DESK.nodes
    ids = {"fixes": _needs_maintenance(),
           "h100": [n.id for n in nodes if n.gpu == "h100-80"],
           "onprem": [n.id for n in nodes if n.capacity == "on-prem"]}[scope]
    res = drain.plan_waves(state.DESK.nodes, workloads(), ids)
    res["nodes"] = ids
    res["scope"] = SCOPES[scope]
    return res


@app.get("/api/findings")
def findings() -> dict:
    return {"findings": state.DESK.findings(), "approved": state.DESK.approved}


@app.post("/api/findings/{fid}/approve")
def approve(fid: str, body: Approve) -> dict:
    try:
        return state.DESK.approve(fid, body.canary)
    except KeyError:
        raise HTTPException(404, "unknown finding") from None
    except PermissionError as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/findings/{fid}/apply")
def apply(fid: str) -> dict:
    try:
        return state.DESK.apply(fid)
    except KeyError:
        raise HTTPException(404, "unknown finding") from None
    except PermissionError as e:
        raise HTTPException(409, str(e)) from None


@app.get("/api/log")
def log() -> dict:
    return {"log": state.DESK.log}


@app.post("/api/reset")
def reset() -> dict:
    state.reset()
    return {"reset": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
