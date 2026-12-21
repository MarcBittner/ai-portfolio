import copy
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from gpufleet import __version__, manifest, schedule, state
from gpufleet.fleet import workloads

HERE = Path(__file__).parent
app = FastAPI(title="gpu-fleet-placement-desk", version=__version__)


class Approve(BaseModel):
    canary: bool = False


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
