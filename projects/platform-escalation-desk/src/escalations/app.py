import os
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ai, checks, terraform
from .data import ALERTS

INFRA = Path(os.environ.get("INFRA_DIR", Path(__file__).resolve().parents[2] / "infra"))
ORIGINAL = (INFRA / "services.tf").read_text()
STATIC = Path(__file__).parent / "static"


class Desk:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        self.source = ORIGINAL
        self.applied: dict[str, str] = {}


desk = Desk()
app = FastAPI(title="Platform escalation desk")


class Change(BaseModel):
    value: int = Field(ge=0, le=100_000)


def _alert(alert_id: str) -> dict:
    for a in ALERTS:
        if a["id"] == alert_id:
            return a
    raise HTTPException(404, "No such alert")


def _plan(alert: dict, value: int) -> dict:
    name, setting = alert["service"], alert["fix"]["setting"]
    after_source = terraform.change(desk.source, name, setting, value)
    before, after = terraform.services(desk.source)[name], terraform.services(after_source)[name]
    results = checks.check(after, alert)
    return {"source": after_source, "diff": terraform.diff(desk.source, after_source), "checks": results,
            "passed": all(r["passed"] for r in results) and before != after,
            "cost_change": round(checks.monthly_cost(after) - checks.monthly_cost(before), 2),
            "summary": f"{setting} {before[setting]} to {after[setting]} on {name}"}


def _state() -> dict:
    current = terraform.services(desk.source)
    return {
        "services": [{"name": n, **s, "monthly_cost": checks.monthly_cost(s),
                      "open_alerts": sum(a["service"] == n and a["id"] not in desk.applied for a in ALERTS)}
                     for n, s in current.items()],
        "alerts": [{**a, "resolved": desk.applied.get(a["id"]), "current": current[a["service"]][a["fix"]["setting"]]}
                   for a in ALERTS],
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    with desk.lock:
        return _state()


@app.post("/api/reset")
def reset():
    with desk.lock:
        desk.reset()
        return _state()


@app.post("/api/alerts/{alert_id}/check")
def check_change(alert_id: str, body: Change):
    with desk.lock:
        plan = _plan(_alert(alert_id), body.value)
    return {k: v for k, v in plan.items() if k != "source"}


@app.post("/api/alerts/{alert_id}/apply")
def apply_change(alert_id: str, body: Change):
    alert = _alert(alert_id)
    with desk.lock:
        if alert_id in desk.applied:
            raise HTTPException(409, "This alert is already resolved")
        plan = _plan(alert, body.value)
        if not plan["passed"]:
            failed = [r["name"] for r in plan["checks"] if not r["passed"]]
            raise HTTPException(409, "Checks failed: " + (", ".join(failed) or "nothing changes"))
        desk.source = plan["source"]
        desk.applied[alert_id] = plan["summary"]
        return _state()


@app.post("/api/alerts/{alert_id}/notes")
def notes(alert_id: str, request: Request):
    alert = _alert(alert_id)
    with desk.lock:
        applied = desk.applied.get(alert_id)
    if not applied:
        raise HTTPException(409, "Apply a fix before writing the notes")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    summary = ai.summary(alert, applied, visitor)
    root_cause = "\n".join([
        f"Incident: {alert['title']} ({alert['priority']})", "", "Summary", summary["text"], "",
        "Impact", alert["impact"], "", "Evidence", *[f"- {e}" for e in alert["evidence"]], "",
        "Root cause", alert["cause"], "", "Fix", applied, "",
        "Follow-up", "- Add the pipeline check that would have refused the old value",
    ])
    runbook = "\n".join([
        f"Runbook: {alert['title']}", f"Service: {alert['service']}", "", "Tier 1",
        "1. Record the time, the alert and what members or fund offices reported",
        "2. Do not change anything in the cloud console", "3. Escalate to the platform on-call with this page", "",
        "Platform on-call (Tier 2)", *[f"{i}. {s}" for i, s in enumerate(alert["runbook"], 1)],
    ])
    return {"note": summary["note"], "root_cause": root_cause, "runbook": runbook}
