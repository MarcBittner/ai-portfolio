import copy
import threading
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import report, rules
from .data import seed

app = FastAPI(title="Client security delivery desk")
lock = threading.Lock()
state = seed()


class Action(BaseModel):
    owner: str = Field("", max_length=80)
    who: str = Field("", max_length=80)
    evidence: str = Field("", max_length=400)
    approver: str = Field("", max_length=80)
    until: str = Field("", max_length=10)
    reason: str = Field("", max_length=300)


class Work(BaseModel):
    institution: str
    service: str = Field(max_length=60)
    hours: int = Field(ge=1, le=400)
    commit: bool = False


class Update(BaseModel):
    text: str = Field(min_length=5, max_length=400)


def view() -> dict:
    today = date.today()
    out = copy.deepcopy(state)
    for f in out["findings"]:
        f["overdue"] = rules.overdue_days(f, today)
    for i in out["institutions"]:
        live = [f for f in out["findings"] if f["institution"] == i["id"] and f["status"] not in ("Closed", "Exception")]
        i["open"], i["late"] = len(live), sum(1 for f in live if f["overdue"])
        i["planned"] += sum(r["hours"] for r in out["requests"] if r["institution"] == i["id"])
    for p in out["team"]:
        p["booked"] = rules.booked(state, p["name"])
    out["escalations"] = rules.escalations(state, today)
    out["services"] = sorted({s for i in out["institutions"] for s in i["services"]} | {"Risk assessment"})
    return out


def find(kind: str, ident: str) -> dict:
    for item in state[kind]:
        if item["id"] == ident:
            return item
    raise HTTPException(404, "Not found")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/desk")
def desk():
    with lock:
        return view()


@app.post("/api/reset")
def reset():
    global state
    with lock:
        state = seed()
        return view()


@app.post("/api/findings/{ident}/{verb}")
def act(ident: str, verb: str, a: Action):
    with lock:
        f = find("findings", ident)
        try:
            if verb == "assign":
                rules.assign(f, a.owner)
            elif verb == "fixed":
                rules.mark_fixed(f, a.who)
            elif verb == "validate":
                rules.validate(f, a.who, a.evidence)
            elif verb == "exception":
                rules.accept_risk(f, a.approver, a.until, a.reason, date.today())
            else:
                raise HTTPException(404, "Unknown action")
        except rules.Refused as e:
            raise HTTPException(409, str(e)) from None
        return view()


@app.post("/api/incidents/{ident}/update")
def incident_update(ident: str, u: Update):
    with lock:
        i = find("incidents", ident)
        i["updates"].append(u.text.strip())
        i["update_due"] = (date.today() + timedelta(days=2)).isoformat()
        return view()


@app.post("/api/requests")
def request_work(w: Work):
    with lock:
        find("institutions", w.institution)
        result = rules.check_request(state, w.institution, w.service, w.hours)
        if w.commit:
            if not result["ok"]:
                raise HTTPException(409, "There is a gap. Resolve it before committing.")
            if len(state["requests"]) >= 50:
                raise HTTPException(409, "Sample data is full. Press Reset sample data.")
            state["requests"].append({"institution": w.institution, "service": w.service, "hours": w.hours,
                                      "person": result["person"]})
        return {**result, "desk": view()}


@app.post("/api/report/{ident}")
def status_report(ident: str, request: Request):
    with lock:
        find("institutions", ident)
        snapshot = copy.deepcopy(state)
    return report.draft(snapshot, ident, date.today(), request.client.host if request.client else "")
