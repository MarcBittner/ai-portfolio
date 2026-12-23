import hashlib
import hmac
import json
import os
import secrets
import threading
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import data, note, review, sync
from .directory import seed

SECRET = os.environ.get("HRIS_WEBHOOK_SECRET", "").encode() or secrets.token_bytes(32)
KINDS = {"employee.hired": "Onboarding", "employee.terminated": "Offboarding", "employee.department_changed": "Role change"}

app = FastAPI(title="Joiner-leaver SCIM desk")
lock = threading.RLock()
state = {}


def reset_state():
    with lock:
        state.clear()
        state.update(directory=seed(), log=[], seen=set(),
                     people={i: {"id": i, "name": n, "department": d, "status": s} for i, n, d, s in data.ROSTER})


reset_state()


def sign(body: bytes) -> str:
    return hmac.new(SECRET, body, hashlib.sha256).hexdigest()


def record(kind, who, steps, note_=None):
    entry = {"kind": kind, "who": who, "steps": steps, "note": note_, "at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")}
    state["log"] = [*state["log"][-49:], entry]
    return entry


def handle(body: bytes, signature: str, visitor=""):
    if not hmac.compare_digest(sign(body).encode(), signature.encode()):
        raise HTTPException(401, "Signature does not match. The event was rejected and nothing changed.")
    try:
        e = json.loads(body)
        kind, pid, name, dept = KINDS[e["type"]], str(e["employee_id"]), str(e["name"]), e["department"]
        data.ROLES[dept]
    except (ValueError, KeyError, TypeError) as err:
        raise HTTPException(422, f"Unreadable HR event: {err}") from err
    with lock:
        if pid not in state["people"] and len(state["people"]) >= 50:
            raise HTTPException(409, "Roster is full. Press Reset sample data.")
        duplicate = body in state["seen"]
        state["seen"].add(body)
        person = {"id": pid, "name": name, "department": dept, "status": "terminated" if kind == "Offboarding" else "active"}
        state["people"][pid] = person
        steps = sync.run(state["directory"], person)
    words = note.write(name, kind, steps, visitor) if steps else None
    with lock:
        entry = record(kind, name, steps, words)
    return {**entry, "employee_id": pid, "duplicate": duplicate, "signature": "verified"}


@app.post("/webhooks/hris")
async def webhook(request: Request):
    body = await request.body()
    if len(body) > 4000:
        raise HTTPException(413, "Event too large")
    return handle(body, request.headers.get("x-signature", ""))


@app.post("/api/hr/{key}")
def send_sample(key: str, request: Request, forged: bool = False):
    """Plays the HR system: signs a sample event and delivers it to the webhook handler."""
    if key not in data.EVENTS:
        raise HTTPException(404, "No such sample event")
    body = json.dumps(data.EVENTS[key], sort_keys=True).encode()
    return handle(body, "0" * 64 if forged else sign(body), request.client.host if request.client else "")


@app.post("/api/retry/{employee_id}")
def retry(employee_id: str):
    with lock:
        person = state["people"].get(employee_id)
        if not person:
            raise HTTPException(404, "No such employee")
        steps = sync.run(state["directory"], person)
        return {**record("Retry", person["name"], steps), "employee_id": employee_id}


class Faults(BaseModel):
    jira_down: bool = False
    slack_rate_limit: bool = False


@app.post("/api/faults")
def faults(f: Faults):
    with lock:
        d = state["directory"]
        d.down = {"jira"} if f.jira_down else set()
        d.rate_limit = {"slack"} if f.slack_rate_limit else set()
    return f


class Fix(BaseModel):
    who: str
    what: str


@app.post("/api/review/fix")
def fix(f: Fix):
    with lock:
        result = review.fix(state["directory"], state["people"], (f.who, f.what))
        if not result:
            raise HTTPException(409, "That finding is already closed")
        record("Review fix", f.who, [result])
    return result


@app.get("/api/state")
def get_state():
    with lock:
        d = state["directory"]
        people = []
        known = {data.email(p["name"]): p for p in state["people"].values()}
        for email in sorted({e for users in d.users.values() for e in users} | set(known)):
            p = known.get(email)
            apps = {a: ({"active": u["active"], "groups": sorted(u["groups"])} if (u := d.users[a].get(email)) else None) for a in data.APPS}
            name = p["name"] if p else next(d.users[a][email]["displayName"] for a in data.APPS if email in d.users[a])
            people.append({"name": name, "email": email, "department": p["department"] if p else None,
                           "status": p["status"] if p else "not in HR", "apps": apps, "mac": d.macs.get(email)})
        return {"apps": data.APPS, "min_macos": data.MIN_MACOS, "people": people,
                "findings": [{k: f[k] for k in ("id", "control", "who", "what")} | {"action": f["step"]["action"]}
                             for f in review.findings(d, state["people"])]}


@app.get("/api/evidence.csv")
def evidence():
    with lock:
        text = review.evidence_csv(review.findings(state["directory"], state["people"]), state["log"])
    return Response(text, media_type="text/csv", headers={"content-disposition": "attachment; filename=access-review.csv"})


@app.get("/scim/{app_name}/v2/Users")
def scim_users(app_name: str):
    if app_name not in data.APPS:
        raise HTTPException(404, "No such app")
    with lock:
        d = state["directory"]
        users = [d.view(app_name, e) for e in sorted(d.users[app_name])]
    return {"schemas": ["urn:ietf:params:scim:api:messages:2.0:ListResponse"], "totalResults": len(users), "Resources": users}


@app.post("/api/reset")
def reset():
    reset_state()
    return {"ok": True}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
