import csv
import io
import threading
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, data, rules

app = FastAPI(title="Rescan-proven fix queue")
WEB = Path(__file__).parent / "web"
LOCK = threading.Lock()
STATE: dict = {}


class Acceptance(BaseModel):
    approver: str = Field(min_length=1, max_length=60)
    control: str = Field(max_length=200)
    days: int


def state() -> dict:
    # Sample dates are relative to the day, so a new day starts from a fresh sample.
    if STATE.get("day") != date.today():
        STATE.clear()
        STATE.update(data.seed(date.today()))
    return STATE


def find(finding_id: str) -> dict:
    for f in state()["findings"]:
        if f["id"] == finding_id:
            return f
    raise HTTPException(404, "No such finding")


def view(f: dict) -> dict:
    today = date.today()
    shown = {k: v for k, v in f.items() if k not in ("config", "followup")}
    shown.update(status=rules.status(f, today), days_left=(f["due"] - today).days, account=data.ACCOUNT,
                 lapsed=f["status"] == "accepted" and today > f["accepted_until"])
    return shown


@app.exception_handler(rules.Refused)
def refused(_: Request, exc: rules.Refused) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=exc.code)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/queue")
def queue() -> dict:
    with LOCK:
        s = state()
        findings = sorted((view(f) for f in s["findings"]), key=lambda f: (f["status"] == "closed", f["due"]))
        live = [f for f in findings if f["status"] in ("open", "reopened")]
        return {"findings": findings, "noise": s["noise"], "start": s["start"], "sla_days": rules.SLA_DAYS,
                "counts": {"alerts": s["alerts"], "findings": len(findings),
                           "noise_alerts": sum(n["alerts"] for n in s["noise"]),
                           "overdue": sum(f["days_left"] < 0 for f in live),
                           "due_week": sum(0 <= f["days_left"] <= 7 for f in live),
                           "unproven": sum(f["ticket_done"] for f in live)}}


@app.post("/api/findings/{finding_id}/rescan")
def rescan(finding_id: str) -> dict:
    with LOCK:
        f = find(finding_id)
        return rules.rescan(f, date.today()) | {"finding": view(f)}


@app.post("/api/findings/{finding_id}/followup")
def followup(finding_id: str) -> dict:
    with LOCK:
        f = find(finding_id)
        return rules.followup(f, date.today()) | {"finding": view(f)}


@app.post("/api/findings/{finding_id}/accept")
def accept(finding_id: str, body: Acceptance) -> dict:
    with LOCK:
        f = find(finding_id)
        rules.accept(f, body.approver, body.control, body.days, date.today())
        return view(f)


@app.post("/api/findings/{finding_id}/note")
def note(finding_id: str, request: Request) -> dict:
    with LOCK:
        f = view(find(finding_id))
    if f["status"] == "closed":
        raise rules.Refused("Already closed: there is nothing to ask for")
    facts = f | {"due": f["due"].isoformat()}
    return ai.note(facts, visitor=request.headers.get("x-visitor-id", "")[:64])


def cell(value) -> str:
    text = "" if value is None else str(value)
    # A spreadsheet would run a cell that starts like a formula.
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


@app.get("/api/evidence.csv")
def evidence() -> Response:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["finding", "title", "resource", "account", "severity", "first_detected", "sla_due", "status",
                "closed_on", "closed_by_rescan", "within_sla", "reopened", "accepted_by", "accepted_until",
                "compensating_control", "history"])
    with LOCK:
        for f in (view(f) for f in state()["findings"]):
            closed = f["status"] == "closed"
            w.writerow([cell(v) for v in (
                f["id"], f["title"], f["resource"], f["account"], f["severity"], f["first_seen"], f["due"],
                f["status"], f["closed_on"], "yes" if closed else "no",
                ("yes" if f["within_sla"] else "no") if closed else ("overdue" if f["days_left"] < 0 else "pending"),
                f["reopens"], f["accepted_by"], f["accepted_until"], f["control"],
                " | ".join(f"{h['on']} {h['event']}" for h in f["history"]))])
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"content-disposition": 'attachment; filename="finding-evidence.csv"'})


@app.post("/api/reset")
def reset() -> dict:
    with LOCK:
        STATE.clear()
        state()
    return {"status": "reset"}


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
