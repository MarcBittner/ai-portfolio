import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import data, evals, llm
from .harness import GUARDS, SCOPES, Refused
from .model import GatewayModel, NoModel
from .runs import Conflict, Run
from .servers import build

app = FastAPI(title="order-agent-harness")
STATIC = Path(__file__).parent / "static"
pool = ThreadPoolExecutor(max_workers=3)
runs: dict[str, Run] = {}
MAX_RUNS = 200


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


class RunIn(BaseModel):
    scenario: str
    model: str = "gateway"


class ApproveIn(BaseModel):
    role: str = "rep"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/info")
def info():
    w = data.world()
    cat = {}
    for n, srv in build(w).items():
        for t in srv.tools.values():
            cat[f"{n}.{t.name}"] = {"write": t.write, "description": t.description}
    return {
        "scenarios": [
            {"id": k, "title": v["title"], "blurb": v["blurb"], "ref": v["ref"]}
            for k, v in data.SCENARIOS.items()
        ],
        "tools": cat,
        "scopes": {a: sorted(t) for a, t in SCOPES.items()},
        "guards": GUARDS,
        "gateway": bool(llm.gateway_url()),
        "as_of": data.AS_OF,
    }


@app.get("/api/messages/{ref}")
def message(ref: str):
    w = data.world()
    item = w["mail"].get(ref) or w["sheets"].get(ref)
    if not item:
        raise HTTPException(404, "no such message")
    return {"id": ref, **item}


@app.post("/api/runs", status_code=202)
def start(body: RunIn, request: Request):
    sc = data.SCENARIOS.get(body.scenario)
    if not sc:
        raise HTTPException(404, "unknown scenario")
    if len(runs) >= MAX_RUNS:
        runs.pop(next(iter(runs)))
    model = (
        GatewayModel(_visitor(request))
        if body.model == "gateway" and llm.gateway_url()
        else NoModel()
    )
    run = Run({"source": sc["source"], "ref": sc["ref"]}, model)
    runs[run.id] = run
    pool.submit(run.go)
    return {"id": run.id}


def _get(rid: str) -> Run:
    if rid not in runs:
        raise HTTPException(404, "unknown run")
    return runs[rid]


@app.get("/api/runs/{rid}")
def get_run(rid: str):
    run = _get(rid)
    v = run.view()
    v["model"] = run.ctx.model.name
    v["age"] = int(time.time() - run.created)
    return v


@app.post("/api/runs/{rid}/approve")
def approve(rid: str, body: ApproveIn):
    if body.role not in ("rep", "manager"):
        raise HTTPException(422, "role must be rep or manager")
    try:
        return _get(rid).approve(body.role)
    except Conflict as e:
        raise HTTPException(409, str(e)) from e
    except Refused as e:
        raise HTTPException(403, e.reason) from e


@app.post("/api/runs/{rid}/reject")
def reject(rid: str):
    try:
        _get(rid).reject()
    except Conflict as e:
        raise HTTPException(409, str(e)) from e
    return {"status": "rejected"}


@app.get("/api/eval")
def eval_report(disable: str = ""):
    off = frozenset(x for x in disable.split(",") if x in GUARDS)
    return evals.run_eval(off)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
