from collections import OrderedDict
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import domain, evaluate, llm

app = FastAPI(title="Warehouse device ring rollout")
STATIC = Path(__file__).parent / "static"
RUNS: OrderedDict[str, dict] = OrderedDict()


class RolloutIn(BaseModel):
    release: str


class DiagnoseIn(BaseModel):
    use_model: bool = True


def _keep(result: dict) -> dict:
    rid = uuid4().hex[:8]
    RUNS[rid] = {"result": result, "diagnosis": None}
    while len(RUNS) > 300:
        RUNS.popitem(last=False)
    return {**result, "id": rid}


def _run(rid: str) -> dict:
    run = RUNS.get(rid)
    if run is None:
        raise HTTPException(404, "unknown or expired run: start the rollout again")
    return run


@app.get("/health")
def health():
    return {"ok": True, "gateway_configured": llm.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"releases": [{"id": k, "label": v["label"], "change": v["change"]} for k, v in domain.RELEASES.items()],
            "checks": [{"key": k, "label": v} for k, v in domain.CHECKS], "previous": domain.PREVIOUS}


@app.post("/api/rollout")
def rollout(body: RolloutIn):
    if body.release not in domain.RELEASES:
        raise HTTPException(422, "unknown release")
    return _keep(domain.rollout(body.release))


@app.post("/api/diagnose/{rid}")
def diagnose(rid: str, body: DiagnoseIn, request: Request):
    run = _run(rid)
    result = run["result"]
    if not result["halted"]:
        raise HTTPException(409, "nothing failed, so there is nothing to diagnose")
    fwd = request.headers.get("x-forwarded-for", "")
    visitor = fwd.split(",")[-1].strip() or (request.client.host if request.client else "")
    d = llm.diagnose(result["release"], result["failed"], body.use_model, visitor)
    release = domain.RELEASES[result["release"]]
    d["fix"] = {"text": release["fix"], "diff": release["diff"]} if d["cause"] == release["fault"] else None
    run["diagnosis"] = d
    return d


@app.post("/api/approve/{rid}")
def approve(rid: str):
    run = _run(rid)
    d = run["diagnosis"]
    if not d or not d.get("fix"):
        raise HTTPException(409, "no checked diagnosis yet, so there is no fix to approve")
    return _keep(domain.rollout(run["result"]["release"], fixed=True))


@app.get("/api/eval")
def eval_report():
    return evaluate.run()
