import copy
import json
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .worker import SCRIPTS, PowerShellError, Worker

HERE = Path(__file__).parent
TICKETS = {t["id"]: t for t in json.loads((HERE / "tickets.json").read_text())}
MAX_SESSIONS = 200

app = FastAPI(title="Client escalation desk")
worker = Worker()
sessions: OrderedDict[str, dict] = OrderedDict()
sessions_lock = threading.Lock()


class Apply(BaseModel):
    client_approved: bool = False


class Close(BaseModel):
    root_cause: str = Field(max_length=2000)


def state(session: str, ticket_id: str) -> dict:
    if ticket_id not in TICKETS:
        raise HTTPException(404, "No such ticket")
    with sessions_lock:
        tickets = sessions.setdefault(session[:64], {})
        sessions.move_to_end(session[:64])
        while len(sessions) > MAX_SESSIONS:
            sessions.popitem(last=False)
        if ticket_id not in tickets:
            environment = copy.deepcopy(TICKETS[ticket_id]["environment"])
            tickets[ticket_id] = {"environment": environment, "before": None, "after": None, "article": None}
        return tickets[ticket_id]


def powershell(ticket_id: str, action: str, environment: dict) -> dict:
    try:
        return worker.run(ticket_id, action, environment)
    except PowerShellError as error:
        raise HTTPException(503, f"PowerShell failed: {error}") from error


def script(ticket_id: str, action: str) -> str:
    return (SCRIPTS / "tickets" / f"{ticket_id}.{action}.ps1").read_text()


def view(session: str, ticket_id: str) -> dict:
    current = state(session, ticket_id)
    ticket = {k: v for k, v in TICKETS[ticket_id].items() if k not in ("environment", "coaching")}
    status = "closed" if current["article"] else "open"
    if status == "open" and current["after"] is not None:
        status = "verified" if all(f["ok"] for f in current["after"]) else "change failed"
    elif status == "open" and current["before"] is not None:
        status = "diagnosed"
    return ticket | {
        "status": status,
        "before": current["before"],
        "after": current["after"],
        "article": current["article"],
        "check_script": script(ticket_id, "check"),
        "fix_script": script(ticket_id, "fix"),
    }


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/tickets")
def tickets(x_session: str = Header("anonymous")) -> list[dict]:
    queue = sorted(TICKETS.values(), key=lambda t: t["sla_minutes"])
    keys = ("id", "number", "client", "priority", "sla_minutes", "title", "raised_by")
    return [{k: t[k] for k in keys} | {"status": view(x_session, t["id"])["status"]} for t in queue]


@app.get("/api/tickets/{ticket_id}")
def ticket(ticket_id: str, x_session: str = Header("anonymous")) -> dict:
    return view(x_session, ticket_id)


@app.post("/api/tickets/{ticket_id}/check")
def check(ticket_id: str, x_session: str = Header("anonymous")) -> dict:
    current = state(x_session, ticket_id)
    findings = powershell(ticket_id, "check", current["environment"])["results"]
    current["before" if current["after"] is None else "after"] = findings
    return view(x_session, ticket_id)


@app.post("/api/tickets/{ticket_id}/apply")
def apply(ticket_id: str, body: Apply, x_session: str = Header("anonymous")) -> dict:
    current = state(x_session, ticket_id)
    if current["before"] is None:
        raise HTTPException(409, "Run the read-only checks before changing anything")
    if not body.client_approved:
        raise HTTPException(409, "Record the client's approval before applying a change")
    if current["after"] is not None:
        raise HTTPException(409, "The change has already been applied")
    changed = powershell(ticket_id, "fix", current["environment"])["environment"]
    current["environment"] = changed
    current["after"] = powershell(ticket_id, "check", changed)["results"]
    return view(x_session, ticket_id)


def article(ticket: dict, current: dict, root_cause: str) -> str:
    def lines(findings: list[dict]) -> str:
        return "\n".join(f"- {'PASS' if f['ok'] else 'FAIL'}: {f['check']}. {f['evidence']}" for f in findings)

    tried = "\n".join(f"- {step}" for step in ticket["tried"])
    return f"""# {ticket["number"]}: {ticket["title"]}

Client: {ticket["client"]}. Priority {ticket["priority"]}.

## Root cause
{root_cause}

## Already tried before escalation
{tried}

## Checks before the change
{lines(current["before"])}

## Change (client approved)
```powershell
{script(ticket["id"], "fix").strip()}
```

## Checks after the change
{lines(current["after"])}

## Follow-up
{ticket["follow_up"]}

## For next time (note to the {ticket["raised_by"]})
{ticket["coaching"]}
"""


@app.post("/api/tickets/{ticket_id}/close")
def close(ticket_id: str, body: Close, x_session: str = Header("anonymous")) -> dict:
    current = state(x_session, ticket_id)
    if current["after"] is None or not all(f["ok"] for f in current["after"]):
        raise HTTPException(409, "Cannot close: the checks have not passed after a change")
    if len(body.root_cause.strip()) < 20:
        raise HTTPException(422, "Write the root cause in at least 20 characters")
    current["article"] = article(TICKETS[ticket_id], current, body.root_cause.strip())
    return view(x_session, ticket_id)


@app.post("/api/reset")
def reset(x_session: str = Header("anonymous")) -> dict:
    with sessions_lock:
        sessions.pop(x_session[:64], None)
    return {"ok": True}
