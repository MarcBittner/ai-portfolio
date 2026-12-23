"""REST API and the single page. State is in memory: a restart or "Reset sample data" restores it."""
import copy
import csv
import io
import threading
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import data, notes, rules

app = FastAPI(title="closeout-readiness-desk")
lock = threading.Lock()
projects = data.sample()
PAGE = Path(__file__).with_name("index.html")
MAX_ACTIONS = 30


class Resolve(BaseModel):
    code: str


class Note(BaseModel):
    note: str = Field(min_length=10, max_length=1500)


def get(pid: str) -> dict:
    if pid not in projects:
        raise HTTPException(404, "No such project")
    return projects[pid]


def record(p: dict, text: str) -> None:
    p["log"].insert(0, {"at": datetime.now(UTC).isoformat(timespec="seconds"), "text": text})
    del p["log"][40:]


@app.get("/", include_in_schema=False)
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/reset")
def reset():
    with lock:
        projects.clear()
        projects.update(data.sample())
    return {"ok": True}


@app.get("/api/portfolio")
def portfolio():
    with lock:
        rows = copy.deepcopy(list(projects.values()))
    return {"projects": [rules.view(p) for p in rows], **rules.summary(rows)}


@app.post("/api/projects/{pid}/resolve")
def resolve(pid: str, body: Resolve):
    with lock:
        p = get(pid)
        found = next((b for b in rules.blockers(p) if b["code"] == body.code), None)
        if p["stage"] != "open" or not found:
            raise HTTPException(409, "That item is no longer open")
        kind, _, arg = body.code.partition(":")
        if kind == "doc":
            p["received"].append(arg)
        elif kind == "item":
            p["inspection"]["open_items"].pop(int(arg))
        elif kind == "sign":
            p["inspection"]["signed_by"] = p["rep"]
        elif kind == "serial":
            p["report_serial"] = p["serial"]
        elif kind == "total":
            p["order_amount"] = p["po_amount"] + sum(
                c["amount"] for c in p["change_orders"] if c["status"] == "approved")
        elif kind == "co":
            next(c for c in p["change_orders"] if c["number"] == arg)["status"] = "approved"
        else:
            p["actions"][int(arg)]["done"] = True
        record(p, f"{found['action']}: {found['text']}")
        return rules.view(p)


@app.post("/api/projects/{pid}/release")
def release(pid: str):
    with lock:
        p = get(pid)
        found = rules.blockers(p)
        if p["stage"] != "open" or found:
            raise HTTPException(409, f"Not ready: {len(found)} item(s) still open" if found else "Already released")
        p["stage"] = "invoiced"
        record(p, f"Released to invoicing for {rules.money(p['order_amount'])}")
        return rules.view(p)


@app.post("/api/projects/{pid}/close")
def close(pid: str):
    with lock:
        p = get(pid)
        if p["stage"] != "invoiced":
            raise HTTPException(409, "Only an invoiced project can be closed")
        p["stage"] = "closed"
        record(p, "Payment recorded and project financially closed")
        return rules.view(p)


@app.get("/api/projects/{pid}/chase-note")
def chase(pid: str):
    with lock:
        return {"text": rules.chase_note(get(pid))}


@app.post("/api/projects/{pid}/call-notes")
def call_notes(pid: str, body: Note, request: Request):
    with lock:
        p = get(pid)
        if p["stage"] != "open":
            raise HTTPException(409, "This project is already invoiced")
        owner = p["rep"]
    visitor = request.client.host if request.client else ""
    items, source = notes.extract(body.note, owner, visitor)
    with lock:
        p = get(pid)
        have = {a["text"] for a in p["actions"]}
        new = [{**i, "done": False} for i in items if i["text"] not in have][:MAX_ACTIONS - len(p["actions"])]
        p["actions"] += new
        record(p, f"Commissioning call logged, {len(new)} action(s) added")
        return {"added": len(new), "source": source, "project": rules.view(p)}


def cell(v) -> str:
    s = str(v)
    return "'" + s if s.startswith(("=", "+", "-", "@")) else s


@app.get("/api/report.csv")
def report():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["project", "customer", "status", "order_total", "days_since_manufactured", "open_items", "holding"])
    for v in portfolio()["projects"]:
        w.writerow([cell(x) for x in (v["id"], v["customer"], v["status"], v["order_amount"], v["age_days"],
                                      len(v["blockers"]), "; ".join(b["text"] for b in v["blockers"]))])
    return PlainTextResponse(out.getvalue(), media_type="text/csv",
                             headers={"content-disposition": "attachment; filename=closeout-status.csv"})
