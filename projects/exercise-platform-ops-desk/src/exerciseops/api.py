import copy
import csv
import io
import threading
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import controls, data, plan

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="exercise-platform-ops-desk")
lock = threading.Lock()
state = data.seed()


class Approval(BaseModel):
    approver: str = Field(min_length=1, max_length=40)


class Plan(BaseModel):
    plan: dict


class Review(BaseModel):
    cause: str = Field(min_length=5, max_length=300)
    fix: str = Field(min_length=5, max_length=300)
    owner: str = Field(min_length=2, max_length=60)
    due: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class Response(BaseModel):
    control: str
    ref: str
    text: str = Field(min_length=10, max_length=300)


def _find(kind: str, item_id: str) -> dict:
    for item in state[kind]:
        if item["id"] == item_id:
            return item
    raise HTTPException(404, f"No such record: {item_id}")


def _view() -> dict:
    view = copy.deepcopy(state)
    for r in view["releases"]:
        r["findings"] = plan.check(r["plan"])
    for s in view["systems"]:
        last = controls.latest_drill(state, s["id"])
        s["last_drill"] = last
        s["passes"] = bool(last) and controls.drill_passes(s, last)
    for e in view["environments"]:
        e["idle"] = controls.idle(e)
    view.update(now=data.NOW, window=[data.WINDOW_START, data.WINDOW_END], exercises=controls.exercises(state),
                controls=controls.controls(state), spend=controls.spend(state))
    return view


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def get_state():
    with lock:
        return _view()


@app.post("/api/reset")
def reset():
    global state
    with lock:
        state = data.seed()
        return _view()


@app.post("/api/releases/{release_id}/plan")
def replace_plan(release_id: str, body: Plan):
    with lock:
        release = _find("releases", release_id)
        if release["shipped"]:
            raise HTTPException(409, "This release has shipped. Its plan is evidence and cannot change.")
        try:
            plan.check(body.plan)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        release["plan"] = body.plan
        return _view()


@app.post("/api/releases/{release_id}/use-fixed-plan")
def use_fixed_plan(release_id: str):
    return replace_plan(release_id, Plan(plan=data.FIXED_PLAN))


@app.post("/api/releases/{release_id}/approve")
def approve(release_id: str, body: Approval):
    with lock:
        release = _find("releases", release_id)
        if release["shipped"]:
            raise HTTPException(409, "This release has already shipped.")
        if body.approver.strip().lower() == release["author"].lower():
            raise HTTPException(409, "The author cannot approve their own release.")
        found = plan.check(release["plan"])
        if found or release["tests"] != "passed":
            reasons = "; ".join(f"{f['resource']}: {f['finding']}" for f in found) or "tests did not pass"
            raise HTTPException(409, f"Release blocked. {reasons}")
        release.update(approver=body.approver.strip(), shipped=data.NOW)
        return _view()


@app.post("/api/incidents/{incident_id}/close")
def close_incident(incident_id: str, body: Review):
    with lock:
        incident = _find("incidents", incident_id)
        if incident["resolved"]:
            raise HTTPException(409, "This incident is already closed.")
        incident.update(resolved=data.NOW, review={"at": data.NOW, **body.model_dump()})
        return _view()


@app.post("/api/systems/{system_id}/drill")
def run_drill(system_id: str):
    """Simulated: restore time is size divided by the assumed restore rate."""
    with lock:
        system = _find("systems", system_id)
        number = len(state["drills"]) + 1
        state["drills"].append({
            "id": f"DR-{number}", "system": system_id, "at": data.NOW + timedelta(minutes=number),
            "restore_min": round(system["size_gb"] / system["gb_per_min"]),
            "data_loss_min": system["backup_age_min"],
        })
        return _view()


@app.post("/api/accounts/{account_id}/disable")
def disable(account_id: str):
    with lock:
        account = _find("accounts", account_id)
        account["disabled"] = account["disabled"] or data.NOW
        return _view()


@app.post("/api/accounts/{account_id}/mfa")
def require_mfa(account_id: str):
    with lock:
        _find("accounts", account_id)["mfa"] = True
        return _view()


@app.post("/api/environments/{env_id}/teardown")
def teardown(env_id: str):
    with lock:
        env = _find("environments", env_id)
        if not controls.idle(env):
            raise HTTPException(409, "Only a range whose exercise has ended can be torn down here.")
        env["teardown"] = True
        return _view()


@app.post("/api/responses")
def respond(body: Response):
    with lock:
        failed = any(c["id"] == body.control and s["ref"] == body.ref and not s["ok"]
                     for c in controls.controls(state) for s in c["samples"])
        if not failed:
            raise HTTPException(404, "No failed test with that control and record.")
        state["responses"][f"{body.control}:{body.ref}"] = body.text
        return _view()


@app.get("/api/report", response_class=PlainTextResponse)
def leadership_report():
    with lock:
        return controls.report(state)


@app.get("/api/evidence.csv")
def evidence():
    with lock:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["control", "description", "record", "result", "evidence", "management_response"])
        for c in controls.controls(state):
            for s in c["samples"]:
                row = [c["id"], c["title"], s["ref"], "pass" if s["ok"] else "exception", s["evidence"],
                       s["response"] or ""]
                writer.writerow(["'" + v if v[:1] in ("=", "+", "-", "@") else v for v in row])
    return PlainTextResponse(out.getvalue(), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=soc2-evidence.csv"})


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
