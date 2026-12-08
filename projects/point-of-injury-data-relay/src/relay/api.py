from __future__ import annotations

import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import evalrun, fhir, handoff, llm, scenario
from .audit import ROLES, scope

app = FastAPI(title="point-of-injury-data-relay", version="0.1.0")
STATIC = Path(__file__).parent / "static"
RUNS: OrderedDict[str, dict] = OrderedDict()
MAX_RUNS = 20


class RunReq(BaseModel):
    fault: str = "none"
    outage: bool = True


class ViewReq(BaseModel):
    run: str
    casualty: str
    role: str = "medic"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _get(run: str, casualty: str) -> tuple[dict, dict]:
    r = RUNS.get(run)
    if r is None or casualty not in r["casualties"]:
        raise HTTPException(404, "unknown run or casualty: run the scenario first")
    return r, r["casualties"][casualty]


def _trail(r: dict) -> dict:
    return {"audit": r["audit"].entries[-8:], "audit_check": r["audit"].verify()}


def _public(run_id: str, r: dict) -> dict:
    cas = {}
    for name, c in r["casualties"].items():
        cas[name] = {k: v for k, v in c.items() if k not in ("records", "kind_hidden_from_ui")}
        cas[name]["lag_minutes"] = scenario.lag_minutes(c)
    return {"run": run_id, "outage": r["outage"], "fault": r["fault"], "seconds": r["seconds"],
            "casualties": cas, "audit": r["audit"].verify()}


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.post("/api/run")
def run(body: RunReq) -> dict[str, Any]:
    if body.fault not in scenario.FAULTS:
        raise HTTPException(422, f"fault must be one of {scenario.FAULTS}")
    r = scenario.run(scenario.DEFAULT_OUTAGE if body.outage else None, body.fault)
    run_id = uuid.uuid4().hex[:8]
    RUNS[run_id] = r
    while len(RUNS) > MAX_RUNS:
        RUNS.popitem(last=False)
    return _public(run_id, r)


@app.post("/api/view")
def view(body: ViewReq) -> dict[str, Any]:
    r, c = _get(body.run, body.casualty)
    if body.role not in ROLES:
        raise HTTPException(422, f"role must be one of {list(ROLES)}")
    readings = [{"ts": x["ts"], **x["v"]} for x in c["records"]]
    v = scope(body.role, body.casualty, readings)
    r["audit"].append(body.role, "read-vitals", v["subject"])
    return {"subject": v["subject"], "fields": v["fields"], "count": len(v["readings"]),
            "latest": v["readings"][-5:], **_trail(r)}


@app.post("/api/fhir")
def fhir_bundle(body: ViewReq) -> dict[str, Any]:
    r, c = _get(body.run, body.casualty)
    if body.role not in ROLES:
        raise HTTPException(422, f"role must be one of {list(ROLES)}")
    subject = scope(body.role, body.casualty, [])["subject"]
    fields = ROLES[body.role]["fields"] if body.role in ROLES else ()
    scoped = [{**x, "v": {k: x["v"][k] for k in fields}} for x in c["records"]]
    b = fhir.bundle(subject, c["device"], scoped)
    r["audit"].append(body.role, "export-fhir", subject)
    return {"bundle": b, "problems": fhir.validate(b), "observations": len(b["entry"]) - 1, **_trail(r)}


@app.post("/api/handoff")
def handoff_note(body: ViewReq, req: Request) -> dict[str, Any]:
    r, c = _get(body.run, body.casualty)
    if body.role not in ROLES:
        raise HTTPException(422, f"role must be one of {list(ROLES)}")
    subject = scope(body.role, body.casualty, [])["subject"]
    readings = [{"ts": x["ts"], **x["v"]} for x in c["records"]]
    f = handoff.facts(subject, readings, c["hub_alerts"], c["sync"])
    out = handoff.write(f, _visitor(req))
    r["audit"].append(body.role, "handoff", subject)
    return {**out, "facts": f, **_trail(r)}


@app.get("/api/eval")
def eval_report() -> dict[str, Any]:
    return evalrun.stored()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
