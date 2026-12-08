"""FastAPI app: fleet drift, ring gate, osquery assistant, guarded remediation, eval."""

import json
import threading
from itertools import count
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from patchguard import __version__, drift, evaluate, fleet, gateway, osq, policy, triage

STATIC = Path(__file__).parent / "static"
FLEET = fleet.build_fleet()
DB = fleet.to_sqlite(FLEET)
DB_LOCK = threading.Lock()
STALE = {d.id for d in FLEET if d.agent_seen_hours > fleet.STALE_HOURS}
CLUSTERS = {c["id"]: c for c in triage.clusters(FLEET)}
PROPOSALS: dict[int, dict] = {}
AUDIT: list[dict] = []
IDS = count(1)
MAX_LOG = 500

app = FastAPI(title="windows-patch-rollout-guardian", version=__version__)


class PolicyIn(BaseModel):
    text: str = Field(max_length=4000)


class QueryIn(BaseModel):
    question: str = Field(default="", max_length=200)
    sql: str = Field(default="", max_length=600)
    engine: str = Field(default="offline", pattern="^(offline|llm)$")
    interval: int = Field(default=3600, ge=0, le=86400)


class NarrativeIn(BaseModel):
    cluster: str
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


class ProposeIn(BaseModel):
    cluster: str


class DecideIn(BaseModel):
    action: str = Field(pattern="^(approve|reject)$")
    reviewer: str = Field(default="endpoint-lead", max_length=40)


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


def _log(event: str, **kw) -> None:
    AUDIT.append({"n": len(AUDIT) + 1, "event": event, **kw})
    del AUDIT[:-MAX_LOG]


def _cluster(cid: str) -> dict:
    if cid not in CLUSTERS:
        raise HTTPException(404, "no such failure cluster")
    return CLUSTERS[cid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "devices": len(FLEET)}


@app.get("/api/config")
def config() -> dict:
    return {
        "llm_gateway": gateway.configured(), "policy": json.dumps(policy.DEFAULT, indent=1),
        "retry": triage.RETRY, "target_build": fleet.TARGET_BUILD, "release": fleet.RELEASE_KB,
    }


@app.post("/api/policy")
def check_policy(body: PolicyIn) -> dict:
    p, errs = policy.parse(body.text)
    if p is None:
        return {"valid": False, "errors": errs, "rings": [], "devices": []}
    return {"valid": True, "errors": [], "rings": policy.evaluate(p, FLEET), "devices": drift.table(FLEET, policy.offered(p))}


@app.get("/api/clusters")
def clusters() -> list[dict]:
    return list(CLUSTERS.values())


@app.post("/api/narrative")
def narrative(body: NarrativeIn, req: Request) -> dict:
    return triage.narrative(_cluster(body.cluster), body.engine, _visitor(req))


@app.post("/api/proposals")
def propose(body: ProposeIn) -> dict:
    c = _cluster(body.cluster)
    pid = next(IDS)
    PROPOSALS[pid] = {"id": pid, "cluster": c["id"], "action": c["action"], "devices": c["count"], "batch": c["batch"],
                      "retry": triage.RETRY, "status": "proposed", "result": None}
    for k in list(PROPOSALS)[:-MAX_LOG]:
        del PROPOSALS[k]
    _log("proposed", proposal=pid, cluster=c["id"], action=c["action"])
    return PROPOSALS[pid]


@app.post("/api/proposals/{pid}/decide")
def decide(pid: int, body: DecideIn) -> dict:
    p = PROPOSALS.get(pid)
    if not p:
        raise HTTPException(404, "no such proposal")
    if p["status"] != "proposed":
        raise HTTPException(409, f"already {p['status']}")
    if body.action == "reject":
        p["status"] = "rejected"
        _log("rejected", proposal=pid, reviewer=body.reviewer)
    else:
        p["status"] = "applied-simulated"
        p["result"] = (f"simulated: {p['batch']} of {p['devices']} devices queued in the first batch; "
                       f"remaining batches wait for the first batch to report healthy")
        _log("approved", proposal=pid, reviewer=body.reviewer)
        _log("simulated-apply", proposal=pid, devices=p["batch"])
    return p


@app.get("/api/audit")
def audit() -> list[dict]:
    return AUDIT[-100:]


@app.post("/api/query")
def query(body: QueryIn, req: Request) -> dict:
    if body.sql.strip():
        plan = {"sql": body.sql.strip(), "engine": "typed", "tier": "offline", "label": "", "lint": [], "note": ""}
    elif body.question.strip():
        plan = osq.question_to_sql(body.question.strip(), body.engine, _visitor(req))
    else:
        raise HTTPException(422, "give a question or a query")
    if not plan["sql"]:
        return {**plan, "result": None}
    plan["lint"] = osq.lint(plan["sql"], body.interval)
    if plan["lint"]:
        return {**plan, "result": None}
    try:
        with DB_LOCK:
            return {**plan, "result": osq.run(DB, plan["sql"], STALE, len(FLEET))}
    except Exception as e:  # sqlite3.Error subclasses and malformed SQL
        return {**plan, "result": None, "lint": [{"rule": "sql-error", "message": str(e)[:160]}]}


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.run()


@app.get("/", include_in_schema=False)
def index_page() -> FileResponse:
    return FileResponse(STATIC / "index.html")
