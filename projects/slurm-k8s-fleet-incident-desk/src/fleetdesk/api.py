from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from fleetdesk import __version__, triage
from fleetdesk.desk import DESK, MAX_UNAVAILABLE, Refused
from fleetdesk.fleet import JOBS

HERE = Path(__file__).parent
app = FastAPI(title="slurm-k8s-fleet-incident-desk", version=__version__)


class Step(BaseModel):
    step: str


def _inc(iid: str) -> dict:
    try:
        return DESK.incident(iid)
    except KeyError:
        raise HTTPException(404, "unknown incident") from None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "nodes": len(DESK.nodes), "incidents": len(DESK.incidents)}


@app.get("/api/fleet")
def fleet() -> dict:
    return {
        "limit_pct": int(MAX_UNAVAILABLE * 100),
        "partitions": DESK.partition_view(),
        "jobs": JOBS,
        "nodes": [{"id": n.id, "scheduler": n.scheduler, "partition": n.partition, "gpus": n.gpus, "gpu_model": n.gpu_model,
                   "state": n.state, "reason": n.reason, "kernel": n.kernel, "driver": n.driver, "jobs": n.jobs}
                  for n in DESK.nodes],
    }


@app.get("/api/incidents")
def incidents() -> list[dict]:
    return [{"id": i["id"], "severity": i["severity"], "title": i["title"], "service": i["affects"]["service"],
             "status": DESK.status(i["id"]), "top": DESK.top(i["id"])["name"], "confidence": DESK.top(i["id"])["score"]}
            for i in DESK.incidents]


@app.get("/api/incidents/{iid}")
def incident(iid: str) -> dict:
    inc = _inc(iid)
    return {**inc, "status": DESK.status(iid), "hypotheses": triage.rank(inc["signals"]), "plan": DESK.plan(iid),
            "partitions": DESK.partition_view()}


@app.post("/api/incidents/{iid}/apply")
def apply(iid: str, body: Step) -> dict:
    _inc(iid)
    try:
        return {"applied": DESK.apply(iid, body.step), "status": DESK.status(iid)}
    except KeyError:
        raise HTTPException(404, "unknown step") from None
    except Refused as e:
        raise HTTPException(409, str(e)) from None


@app.get("/api/incidents/{iid}/customer-note")
def note(iid: str) -> dict:
    _inc(iid)
    return DESK.customer_note(iid)


@app.get("/api/log")
def log() -> list[dict]:
    return DESK.log


@app.post("/api/reset")
def reset() -> dict:
    DESK.reset()
    return {"status": "reset"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
