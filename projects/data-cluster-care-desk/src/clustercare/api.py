from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ValidationError

from . import checks, plan, slo
from .fleet import FLEET
from .readings import MODELS

app = FastAPI(title="Data cluster care desk")
STATIC = Path(__file__).parent / "static"
RANK = {"critical": 0, "warning": 1, "ok": 2}


class Submitted(BaseModel):
    readings: dict | None = None


def lookup(pid):
    if pid not in FLEET:
        raise HTTPException(404, "No such platform")
    return FLEET[pid]


def parse(entry, readings):
    try:
        return MODELS[entry["engine"]](**(entry["readings"] if readings is None else readings))
    except ValidationError as e:
        bad = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:4])
        raise HTTPException(422, f"Readings not accepted. {bad}") from None


def view(pid, entry, r):
    found = checks.run(entry["engine"], r)
    worst = min((f.severity for f in found), key=RANK.get, default="ok")
    return {
        "id": pid, "client": entry["client"], "name": entry["name"], "engine": entry["engine"], "env": entry["env"],
        "worst": worst, "critical": sum(f.severity == "critical" for f in found), "findings_count": len(found),
        "budget": slo.budget(*entry["slo"]),
        "days_to_85": slo.days_to_watermark(r.disk_used_gb, r.disk_total_gb, r.daily_growth_gb, checks.DISK_WARN),
        "findings": [{"id": f.id, "severity": f.severity, "title": f.title, "evidence": f.evidence, "risk": f.risk}
                     for f in found],
    }


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/platforms")
def platforms():
    rows = [view(pid, e, parse(e, None)) for pid, e in FLEET.items()]
    return sorted(rows, key=lambda v: (RANK[v["worst"]], -v["critical"], v["budget"]["left_pct"]))


@app.get("/api/platforms/{pid}")
def platform(pid: str):
    e = lookup(pid)
    return view(pid, e, parse(e, None)) | {
        "readings": e["readings"], "alerts": slo.alerts(e["alerts"]),
        "alert_rule": slo.burn_rate_rule(pid, e["slo"][0]),
    }


@app.post("/api/platforms/{pid}/check")
def check(pid: str, body: Submitted):
    e = lookup(pid)
    return view(pid, e, parse(e, body.readings))


@app.post("/api/platforms/{pid}/plan")
def make_plan(pid: str, body: Submitted):
    e = lookup(pid)
    return plan.build(e["engine"], e["client"], e["name"], parse(e, body.readings))
