from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from scsd import __version__, brief, posture, sync, troubleshoot
from scsd.sim import CONNECTORS, PAGE, SCENARIOS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="saas-connector-sync-desk", version=__version__)


class RunIn(BaseModel):
    connector: str = "drive"
    scenario: str = "rate-limited"
    policy: str = "resilient"


class BriefIn(RunIn):
    model: bool = True


class SloIn(BaseModel):
    runs: list[dict] = Field(default_factory=list, max_length=200)


def _run(body: RunIn) -> dict:
    if body.connector not in CONNECTORS:
        raise HTTPException(404, "unknown connector")
    if body.scenario not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    if body.policy not in sync.POLICIES:
        raise HTTPException(404, "unknown policy")
    return sync.execute(body.connector, body.scenario, body.policy)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalog")
def catalog():
    return {"connectors": {k: {"name": c["name"], "kind": c["kind"], "what": c["what"], "objects": c["count"],
                               "pages": -(-c["count"] // PAGE), "limit": f"{c['limit']} calls per {int(c['window'])} s"}
                           for k, c in CONNECTORS.items()},
            "scenarios": SCENARIOS, "policies": {k: v for k, v in sync.POLICIES.items()}}


@app.post("/api/sync")
def run_sync(body: RunIn):
    res = _run(body)
    res["posture"] = posture.evaluate(body.connector, res.pop("store"), res["reconciliation"]["source_objects"])
    res["diagnosis"] = troubleshoot.diagnose(res)
    return res


@app.post("/api/note")
def run_note(body: BriefIn, x_visitor_id: str = Header(default="")):
    res = _run(body)
    return brief.note(res, troubleshoot.diagnose(res), body.model, x_visitor_id)


@app.post("/api/slo")
def run_slo(body: SloIn):
    return troubleshoot.slo(body.runs)
