from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine
from .sites import TICKETS, VLANS

app = FastAPI(title="Site network triage desk")
STATIC = Path(__file__).parent / "static"


class Changes(BaseModel):
    applied: list[str] = Field(default_factory=list, max_length=40)


class Test(Changes):
    site: str
    client: str
    dest: str


PORTS = {"wms.corp.example": 443, "print.corp.example": 631, "apps.corp.example": 443}


def _state(applied):
    try:
        return engine.replay(applied, TICKETS)
    except ValueError as err:
        raise HTTPException(409, str(err)) from err


def _note(t, r, done):
    if r["ok"]:
        changes = "; ".join(done) or "none"
        return f"To {t['who']}: fixed and tested end to end. Please try again.\nTicket note {t['id']}: changes: {changes}."
    return (f"To {t['who']}: we found where it stops and are preparing the change.\n"
            f"Ticket note {t['id']}: stops at {next(c['step'] for c in r['checks'] if not c['ok'])}. {r['cause']}.")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/desk")
def desk(body: Changes):
    state = _state(body.applied)
    history = engine.replay([], TICKETS)
    log = []
    for fid in body.applied:
        fix = engine.available(history, TICKETS)[fid]
        log.append(fix)
        engine.apply(history, fid)
    tickets = []
    for t in TICKETS:
        r = engine.trace(state, t["site"], t["client"], t["dest"], t["port"])
        mine = [f["title"] for f in log if f["id"].split(":")[1] == (t["client"][4:] if t["client"].startswith("vpn:") else t["site"])]
        tickets.append({**t, "result": r, "note": _note(t, r, mine)})
    audit = engine.audit(state)
    sites = [{"id": k, "name": s["name"], "gear": s["gear"],
              "open": sum(1 for t in tickets if t["site"] == k and not t["result"]["ok"]),
              "findings": sum(1 for a in audit if a["site"] == k and not a["ok"])} for k, s in state["sites"].items()]
    ssids = list(next(iter(state["sites"].values()))["ssids"])
    return {"sites": sites, "tickets": tickets, "audit": audit, "log": log, "vlans": VLANS,
            "clients": [f"ssid:{x}" for x in ssids] + ["port:label-printer"], "dests": list(PORTS)}


@app.post("/api/test")
def test_path(body: Test):
    state = _state(body.applied)
    allowed = {f"ssid:{x}" for x in ("Warehouse-Scan", "Staff", "Guest")} | {"port:label-printer"}
    if body.site not in state["sites"] or body.client not in allowed or body.dest not in PORTS:
        raise HTTPException(422, "unknown site, device or destination")
    return engine.trace(state, body.site, body.client, body.dest, PORTS[body.dest])
