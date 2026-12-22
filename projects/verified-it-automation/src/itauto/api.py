import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import company, intake
from .engine import FAULTS, Desk, Refused

STATIC = Path(__file__).parent / "static"

INBOX = [
    {"id": "onboard", "from": "Rippling webhook", "title": "New hire: Ines Duarte, Support Engineer, Lisbon"},
    {"id": "offboard", "from": "Rippling webhook", "title": "Leaving today: Tomas Reyes, Platform Engineer"},
    {"id": "role", "from": "Rippling webhook", "title": "Role change: Priya Raman, Support to Data Engineer"},
    {"id": "figma", "from": "Slack, Lena Fischer", "title": "I need Figma for the onboarding mockups"},
    {"id": "mfa", "from": "Slack, Sam Okafor", "title": "New phone, my authenticator codes stopped working"},
    {"id": "admin", "from": "Slack, Marco Bianchi", "title": "Give me admin on production so I can debug"},
]
LIFECYCLE = {"onboard": ("onboarding", "Ines Duarte"), "offboard": ("offboarding", "Tomas Reyes"),
             "role": ("role change", "Priya Raman")}
CHAT = {"figma": "Lena Fischer", "mfa": "Sam Okafor", "admin": "Marco Bianchi"}

app = FastAPI(title="Verified IT automation")
lock = threading.Lock()
desk = Desk()
opened: dict[str, str] = {}


class Fault(BaseModel):
    on: bool


class Approval(BaseModel):
    approver: str = Field(max_length=60)


class Ask(BaseModel):
    person: str = Field(max_length=60)
    text: str = Field(min_length=3, max_length=300)


def handle(person: str, got: dict, text: str) -> dict:
    source = f"Slack, read by {got['reader']}"
    note = f"\"{text}\"" + (f" ({got['note']})" if got["note"] else "")
    if got["intent"] == "app_access" and got["app"]:
        return desk.app_request(person, got["app"], source, note)
    if company.PEOPLE[person][3] == "left":
        raise Refused(f"HR shows {person} has left.")
    if got["intent"] == "mfa_reset":
        changes = [("google", "sessions", False), ("google", "mfa-device", False), ("google", "mfa-setup-link", True)]
        run = desk.new_run("MFA reset", f"MFA reset for {person}", person, changes, source, person, note)
        for step in run["steps"]:
            step["approval"] = True  # a reset is how an account gets stolen, so a manager confirms it is them
        return run
    if got["intent"] == "privileged_access":
        return desk.escalate(person, f"Privileged access asked by {person}", source,
                             f"Admin and production access is never granted from chat. {company.PEOPLE[person][2]} "
                             "needs to raise a role change in the HR system, which then runs with approval.", note)
    return desk.escalate(person, f"Unrecognised request from {person}", source,
                         "No automation matches this yet. Handed to a person with the message; a repeat of it is the "
                         "next workflow to build.", note)


def guarded(fn):
    with lock:
        try:
            return fn()
        except Refused as why:
            raise HTTPException(409, str(why)) from None
        except KeyError:
            raise HTTPException(404, "not found") from None


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state():
    return guarded(lambda: {
        "inbox": [{**i, "run": opened.get(i["id"], "")} for i in INBOX], "runs": desk.runs,
        "people": [n for n, p in company.PEOPLE.items() if p[3] != "left"], "approvers": company.APPROVERS,
        "faults": {k: {"label": v, "on": desk.faults.get(k, 0) > 0} for k, v in FAULTS.items()},
        "metrics": desk.metrics(), "drift": desk.sweep(), "audit": desk.audit[-40:],
        "audit_intact": desk.audit_intact()})


@app.post("/api/inbox/{item}/run")
def run_item(item: str, request: Request):
    title = next((i["title"] for i in INBOX if i["id"] == item), None)
    if title is None:
        raise HTTPException(404, "not found")
    # The model call is made outside the lock so a slow model cannot stall other visitors.
    got = intake.read(title, request.headers.get("x-visitor-id", "")) if item in CHAT else None

    def go():
        if item in opened:
            return desk.get(opened[item])
        if item in LIFECYCLE:
            kind, name = LIFECYCLE[item]
            run = desk.new_run(kind, f"{kind.capitalize()}: {name}", name, desk.diff(name), "Rippling webhook", "HR")
        else:
            run = handle(CHAT[item], got, title)
        opened[item] = run["id"]
        return desk.execute(run) if run["kind"] != "escalation" else run

    return guarded(go)


@app.post("/api/ask")
def ask(body: Ask, request: Request):
    if body.person not in company.PEOPLE:
        raise HTTPException(404, "unknown employee")
    got = intake.read(body.text, request.headers.get("x-visitor-id", ""))

    def go():
        run = handle(body.person, got, body.text)
        return desk.execute(run) if run["kind"] != "escalation" else run

    return guarded(go)


@app.post("/api/sweep/{person}/fix")
def fix(person: str):
    def go():
        changes = desk.diff(person) if person in company.PEOPLE else []
        if not changes:
            raise Refused("Nothing to fix for that person.")
        run = desk.new_run("access check", f"Close gaps: {person}", person, changes, "access check", "IT automation")
        return desk.execute(run)

    return guarded(go)


@app.post("/api/runs/{run_id}/approve")
def approve(run_id: str, body: Approval):
    return guarded(lambda: desk.approve(run_id, body.approver))


@app.post("/api/runs/{run_id}/resume")
def resume(run_id: str):
    return guarded(lambda: desk.resume(run_id))


@app.get("/api/runs/{run_id}/evidence")
def evidence(run_id: str):
    return guarded(lambda: desk.evidence(run_id))


@app.post("/api/faults/{name}")
def fault(name: str, body: Fault):
    return guarded(lambda: desk.set_fault(name, body.on) or {"ok": True})


@app.post("/api/reset")
def reset():
    def go():
        global desk
        desk = Desk()
        opened.clear()
        return {"ok": True}

    return guarded(go)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
