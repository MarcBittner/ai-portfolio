import copy
import json
import threading
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from . import gate, ledger, sample
from .controls import CONTROLS, label

app = FastAPI(title="Release gate and audit evidence")
STATIC = Path(__file__).parent / "static"
LOCK = threading.RLock()
STATE = sample.state(date.today())


class Approval(BaseModel):
    approver: str = Field(min_length=2, max_length=60)


class Acceptance(BaseModel):
    reason: str = Field(min_length=10, max_length=300)
    days: int = Field(ge=1, le=30)


def _release(service: str) -> dict:
    if service not in STATE["releases"]:
        raise HTTPException(404, "Unknown service")
    return STATE["releases"][service]


def _vuln(vid: str) -> dict:
    for v in STATE["vulns"]:
        if v["id"] == vid:
            return v
    raise HTTPException(404, "Unknown finding")


def _record(control: str, result: str, subject: str, detail: str) -> None:
    ledger.append(STATE["evidence"], control, result, subject, detail)


def _stale(service: str) -> None:
    STATE["releases"][service]["gate"] = None


def _view() -> dict:
    today = date.today()
    vulns = [
        {**v, "due_in": gate.due_in(v, today), "blocks": gate.blocks_release(v, today)}
        for v in STATE["vulns"]
    ]
    controls = []
    for key in CONTROLS:
        records = [r for r in STATE["evidence"] if r["control"] == key]
        latest = {}
        for r in records:
            latest[r["subject"].split("@")[0]] = r["result"]
        status = "no evidence yet"
        if records:
            status = "failing" if "fail" in latest.values() else "evidence on file"
        controls.append({**label(key), "records": len(records), "status": status})
    releases = []
    for r in STATE["releases"].values():
        fixed = sample.PLANS[r["service"]][1]
        releases.append({**r, "fix_available": r["plan"] != fixed})
    return {
        "releases": releases,
        "vulns": vulns,
        "controls": controls,
        "evidence": STATE["evidence"],
    }


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def get_state():
    with LOCK:
        return _view()


@app.post("/api/releases/{service}/gate")
def run_gate(service: str):
    with LOCK:
        rel = _release(service)
        mine = [v for v in STATE["vulns"] if v["service"] == service]
        result = gate.evaluate(rel["plan"], mine, date.today())
        rel["gate"] = result
        subject = f"{service}@{rel['commit']}"
        for key, ok in result["controls"].items():
            problems = [f["problem"] for f in result["findings"] if f["control"]["key"] == key]
            _record(key, "pass" if ok else "fail", subject, "; ".join(problems) or "No findings")
        return _view()


@app.post("/api/releases/{service}/fix")
def apply_fix(service: str):
    with LOCK:
        _release(service)["plan"] = copy.deepcopy(sample.PLANS[service][1])
        _stale(service)
        return _view()


@app.post("/api/releases/{service}/approve")
def approve(service: str, body: Approval):
    with LOCK:
        rel = _release(service)
        approver = body.approver.strip()
        if not rel["gate"] or not rel["gate"]["passed"]:
            raise HTTPException(409, "Run the security gate and clear every finding first")
        if approver.casefold() == rel["author"].casefold():
            raise HTTPException(409, "The author of a change cannot approve it")
        if rel["released_by"]:
            raise HTTPException(409, "Already released")
        rel["released_by"] = approver
        _record(
            "change",
            "pass",
            f"{service}@{rel['commit']}",
            f"Written by {rel['author']}, approved by {approver}, gate passed",
        )
        return _view()


@app.post("/api/vulns/{vid}/patch")
def patch(vid: str):
    with LOCK:
        v = _vuln(vid)
        if v["status"] == "patched":
            raise HTTPException(409, "Already patched")
        late = gate.due_in(v, date.today()) < 0
        v["status"] = "patched"
        _stale(v["service"])
        _record(
            "vulnerability",
            "pass",
            f"{v['service']}@{v['id']}",
            f"{v['package']} upgraded to {v['fixed_in']}"
            + (" after its deadline" if late else " within its deadline"),
        )
        return _view()


@app.post("/api/vulns/{vid}/accept")
def accept(vid: str, body: Acceptance):
    with LOCK:
        v = _vuln(vid)
        if v["status"] == "patched":
            raise HTTPException(409, "Already patched")
        v["accepted_until"] = (date.today() + timedelta(days=body.days)).isoformat()
        v["reason"] = body.reason.strip()
        _stale(v["service"])
        _record(
            "risk",
            "pass",
            f"{v['service']}@{v['id']}",
            f"Risk accepted until {v['accepted_until']}: {v['reason']}",
        )
        return _view()


@app.get("/api/evidence/verify")
def verify():
    with LOCK:
        bad = ledger.verify(STATE["evidence"])
        return {"intact": bad is None, "first_bad": bad, "records": len(STATE["evidence"])}


@app.get("/api/evidence/pack")
def pack():
    with LOCK:
        view = _view()
        body = {"controls": view["controls"], "records": view["evidence"]}
        return Response(
            json.dumps(body, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="audit-pack.json"'},
        )


@app.post("/api/reset")
def reset():
    with LOCK:
        STATE.clear()
        STATE.update(sample.state(date.today()))
        return _view()
