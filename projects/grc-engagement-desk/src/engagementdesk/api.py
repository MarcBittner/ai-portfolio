import os
import threading
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import rules, sample
from .library import CONTROLS

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
app = FastAPI(title="GRC engagement desk")
lock = threading.Lock()
state = {"clients": sample.build()}


class Assign(BaseModel):
    analyst: str


def find(client_id: str) -> dict:
    for c in state["clients"]:
        if c["id"] == client_id:
            return c
    raise HTTPException(404, "No such client")


def outlooks() -> dict:
    return rules.forecast(state["clients"], sample.ANALYSTS, date.today())


def summary(c: dict, outlook: dict) -> dict:
    keys = ("id", "name", "audit", "cloud", "tool", "analyst", "escalation", "signed_off")
    return {**{k: c[k] for k in keys}, **outlook, "gaps": len(rules.gaps(c)), "readiness": rules.readiness(c)}


def portfolio() -> dict:
    out = outlooks()
    order = {"will miss": 0, "at risk": 1, "on track": 2}
    clients = sorted((summary(c, out[c["id"]]) for c in state["clients"]),
                     key=lambda c: (order[c["status"]], c["slack_days"]))
    pod = []
    for key, a in sample.ANALYSTS.items():
        mine = [c for c in clients if c["analyst"] == key]
        pod.append({"id": key, **a, "clients": len(mine), "gaps": sum(c["gaps"] for c in mine),
                    "fix_days": sum(c["fix_days"] for c in mine),
                    "late": sum(c["status"] == "will miss" for c in mine)})
    return {"clients": clients, "pod": pod}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/portfolio")
def get_portfolio():
    with lock:
        return portfolio()


@app.get("/api/clients/{client_id}")
def get_client(client_id: str):
    with lock:
        c = find(client_id)
        controls = []
        for key, row in c["evidence"].items():
            meta = CONTROLS[key]
            clauses = {f: meta["clauses"][f] for f in c["frameworks"] if f in meta["clauses"]}
            controls.append({"id": key, "name": meta["name"], "clauses": clauses, "gap": rules.gap(key, row),
                             "fix_days": meta["fix_days"], "fresh_days": meta["fresh_days"], **row})
        controls.sort(key=lambda x: (x["gap"] is None, -x["fix_days"]))
        return {**summary(c, outlooks()[client_id]), "controls": controls}


@app.post("/api/clients/{client_id}/controls/{control_id}/recollect")
def recollect(client_id: str, control_id: str):
    with lock:
        row = find(client_id)["evidence"].get(control_id)
        if row is None:
            raise HTTPException(404, "No such control for this client")
        row.update(passed=True, age_days=0, detail="Fix recorded, check passed today")
        return portfolio()


@app.post("/api/clients/{client_id}/assign")
def assign(client_id: str, body: Assign):
    with lock:
        if body.analyst not in sample.ANALYSTS:
            raise HTTPException(422, "No such analyst")
        find(client_id)["analyst"] = body.analyst
        return portfolio()


@app.post("/api/clients/{client_id}/signoff")
def signoff(client_id: str):
    with lock:
        c = find(client_id)
        open_gaps = rules.gaps(c)
        if open_gaps:
            names = ", ".join(CONTROLS[k]["name"] for k in open_gaps)
            raise HTTPException(409, f"Not ready to sign off. {len(open_gaps)} open: {names}.")
        c["signed_off"] = True
        return portfolio()


@app.post("/api/clients/{client_id}/escalation/close")
def close_escalation(client_id: str):
    with lock:
        find(client_id)["escalation"] = None
        return portfolio()


@app.get("/api/clients/{client_id}/update")
def update(client_id: str):
    with lock:
        c = find(client_id)
        return {"text": rules.client_update(c, outlooks()[client_id], sample.ANALYSTS[c["analyst"]]["name"])}


@app.post("/api/reset")
def reset():
    with lock:
        state["clients"] = sample.build()
        return portfolio()
