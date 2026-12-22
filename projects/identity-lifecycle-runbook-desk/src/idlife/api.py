from collections import Counter
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import apps, directory, lifecycle

app = FastAPI(title="identity-lifecycle-runbook-desk")
STATIC = Path(__file__).parent / "static"
APPROVERS = ["R. Haddad (security owner)", "M. Sorensen (account owner)"]
REQUESTER = "you (operator)"
lock = Lock()
state: dict = {}


def reset_state() -> None:
    state["people"] = directory.build()
    state["audit"] = []


reset_state()


class Run(BaseModel):
    approver: str | None = None


def person(pid: str) -> directory.Identity:
    if pid not in state["people"]:
        raise HTTPException(404, "no such identity")
    return state["people"][pid]


def privileged(p: directory.Identity) -> int:
    return sum(a[0] in directory.PRIVILEGED for a in p.assignments)


def row(p: directory.Identity, event: str) -> dict:
    steps = lifecycle.plan(p)
    return {
        "id": p.id, "name": p.name, "upn": p.upn, "kind": p.kind, "role": p.role, "event": event,
        "steps": len(steps), "privileged": privileged(p),
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/queue")
def queue(event: str = "", limit: int = 40) -> dict:
    people = state["people"].values()
    found = [(p, e) for p in people if (e := lifecycle.classify(p))]
    counts = Counter(e for _, e in found)
    found.sort(key=lambda pe: (lifecycle.EVENTS.index(pe[1]), -privileged(pe[0]), -len(pe[0].assignments), pe[0].id))
    shown = [row(p, e) for p, e in found if not event or e == event]
    return {
        "today": directory.TODAY.isoformat(),
        "identities": len(state["people"]),
        "assignments": sum(len(p.assignments) for p in people),
        "counts": {e: counts.get(e, 0) for e in lifecycle.EVENTS},
        "total": len(shown),
        "rows": shown[: max(1, min(limit, 500))],
        "approvers": APPROVERS,
    }


@app.get("/api/identities/{pid}")
def identity(pid: str) -> dict:
    p = person(pid)
    return {
        "name": p.name, "upn": p.upn, "kind": p.kind, "role": p.role, "hr_status": p.hr_status,
        "end_date": p.end_date, "exists": p.exists, "enabled": p.enabled, "groups": p.groups,
        "assignments": [
            {"name": directory.key(a), "last_used": p.last_used.get(directory.key(a))} for a in p.assignments
        ],
        **lifecycle.lambda_handler({"identity": directory.to_record(p)}),
    }


@app.post("/api/identities/{pid}/run")
def run(pid: str, body: Run) -> dict:
    with lock:
        p = person(pid)
        event = lifecycle.classify(p)
        steps = lifecycle.plan(p)
        if lifecycle.needs_approval(steps) and body.approver not in APPROVERS:
            raise HTTPException(403, "This plan grants privileged access. Choose an approver who is not the requester.")
        lifecycle.apply(p, steps)
        entry = {
            "id": p.id, "name": p.name, "event": event, "steps": len(steps), "by": REQUESTER,
            "approved_by": body.approver if lifecycle.needs_approval(steps) else None,
        }
        if steps:
            state["audit"].insert(0, entry)
    return {"applied": len(steps), "remaining": len(lifecycle.plan(p))}


@app.get("/api/audit")
def audit() -> list[dict]:
    return state["audit"][:50]


@app.get("/api/apps")
def applications() -> list[dict]:
    return apps.report()


@app.post("/api/reset")
def reset() -> dict:
    with lock:
        reset_state()
    return {"status": "reset"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
