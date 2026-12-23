import os
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, schedule
from .plan import DEPENDS, STAGES, TASKS

app = FastAPI(title="Site launch path")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
PLAN = {key: {"stage": stage, "title": title, "days": days, "team": team, "source": source}
        for key, stage, title, days, team, source in TASKS}


class Reason(BaseModel):
    reason: str = Field(min_length=10, max_length=200)


class Update(BaseModel):
    event_id: str = Field(min_length=1, max_length=80)
    site: str
    task: str
    status: Literal["approved", "rejected", "delayed"]
    sequence: int = Field(ge=0)
    expected: date | None = None
    note: str = Field(default="", max_length=200)


def load(c, site: dict) -> dict:
    today = date.today()
    rows = {r["key"]: r for r in c.execute("SELECT * FROM tasks WHERE site_id = %s", (site["id"],))}
    tasks = [{**PLAN[key], "key": key, **{f: rows[key][f] for f in
              ("id", "done", "overridden", "blocked", "expected", "sequence")}} for key, *_ in TASKS]
    live, chain = schedule.forecast(tasks, DEPENDS, today)
    for t in tasks:
        t["waiting_on"] = [PLAN[d]["title"] for d in schedule.waiting_on(t["key"], tasks, DEPENDS)]
        t["critical"] = t["key"] in chain
    by_key = {t["key"]: t for t in tasks}
    late = (live - site["target"]).days
    blocked = [t for t in tasks if t["blocked"]]
    holder = next((by_key[k] for k in chain if by_key[k]["blocked"]), by_key[chain[0]] if chain else None)
    stage = next((t["stage"] for t in tasks if not t["done"]), "Live")
    return {**site, "stage": stage, "forecast": live, "days_late": late,
            "risk": "late" if late > 0 else "blocked" if blocked else "tight" if late > -7 else "ok",
            "holding": holder and {"title": holder["title"], "team": holder["team"], "blocked": holder["blocked"]},
            "chain": [PLAN[k]["title"] for k in chain], "tasks": tasks}


def find(c, code: str, lock: bool = False) -> dict:
    row = c.execute("SELECT * FROM sites WHERE code = %s" + (" FOR UPDATE" if lock else ""), (code,)).fetchone()
    if not row:
        raise HTTPException(404, "No such site")
    return row


def detail(c, site: dict) -> dict:
    inbox = c.execute("SELECT event_id, key, status, outcome, detail FROM inbox WHERE site_id = %s", (site["id"],))
    audit = c.execute("SELECT id, actor, action, at, left(hash, 10) AS hash FROM audit WHERE site_id = %s "
                      "ORDER BY id DESC LIMIT 20", (site["id"],))
    return {**load(c, site), "inbox": inbox.fetchall(), "audit": audit.fetchall(), "audit_intact": db.intact(c)}


def task_row(c, task_id: int) -> tuple[dict, dict]:
    row = c.execute("SELECT s.code, t.key FROM tasks t JOIN sites s ON s.id = t.site_id WHERE t.id = %s",
                    (task_id,)).fetchone() if 0 < task_id < 2**31 else None
    if not row:
        raise HTTPException(404, "No such task")
    site = find(c, row["code"], lock=True)
    return site, next(t for t in load(c, site)["tasks"] if t["key"] == row["key"])


def finish(c, task_id: int, overridden: bool = False) -> None:
    c.execute("UPDATE tasks SET done = true, overridden = %s, blocked = NULL, expected = NULL WHERE id = %s",
              (overridden, task_id))


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM sites LIMIT 1")
    return {"status": "ok", "database": "postgresql"}


@app.get("/api/portfolio")
def portfolio() -> dict:
    with db.connect() as c:
        sites = [load(c, s) for s in c.execute("SELECT * FROM sites ORDER BY id").fetchall()]
    return {"today": date.today(), "stages": STAGES,
            "sites": [{k: v for k, v in s.items() if k not in ("tasks", "chain")} for s in sites]}


@app.get("/api/sites/{code}")
def site(code: str) -> dict:
    with db.connect() as c:
        return detail(c, find(c, code))


@app.post("/api/tasks/{task_id}/complete")
def complete(task_id: int) -> dict:
    with db.connect() as c:
        site, task = task_row(c, task_id)
        if task["done"]:
            raise HTTPException(409, "Already done")
        if task["source"]:
            raise HTTPException(409, f"Only the {task['source'].lower()} can close this. Send an update instead.")
        if task["waiting_on"]:
            raise HTTPException(409, "Waiting on: " + ", ".join(task["waiting_on"]))
        finish(c, task_id)
        db.record(c, site["id"], task["team"], f"Completed: {task['title']}")
        return detail(c, site)


@app.post("/api/tasks/{task_id}/override")
def override(task_id: int, body: Reason) -> dict:
    with db.connect() as c:
        site, task = task_row(c, task_id)
        if task["done"]:
            raise HTTPException(409, "Already done")
        finish(c, task_id, overridden=True)
        db.record(c, site["id"], "Launch lead", f"Override: {task['title']}. Reason: {body.reason}")
        return detail(c, site)


@app.post("/api/updates")
def update(u: Update) -> dict:
    """An update from the permit portal or ERP. Safe to deliver twice or out of order."""
    with db.connect() as c:
        site = find(c, u.site, lock=True)
        task = next((t for t in load(c, site)["tasks"] if t["key"] == u.task and t["source"]), None)
        if not task:
            raise HTTPException(422, "That task is not reported by an outside system")
        if u.status == "delayed" and not (u.expected and u.expected <= date.today() + timedelta(days=1000)):
            raise HTTPException(422, "A delay needs a new date within 1000 days")
        if c.execute("SELECT 1 FROM inbox WHERE event_id = %s", (u.event_id,)).fetchone():
            outcome, why = "duplicate", "Already received. Nothing changed."
        elif u.sequence <= task["sequence"]:
            outcome, why = "out of date", "A newer update was already applied. Nothing changed."
        elif task["done"]:
            outcome, why = "exception", "The task is already done. A person needs to check this."
        elif u.status == "approved" and task["waiting_on"]:
            outcome, why = "exception", "Approved before: " + ", ".join(task["waiting_on"]) + ". Held for a person."
        else:
            outcome, why = "applied", "Plan and launch date updated."
            if u.status == "approved":
                finish(c, task["id"])
            elif u.status == "rejected":
                c.execute("UPDATE tasks SET blocked = %s, expected = NULL WHERE id = %s",
                          (u.note or "Rejected, needs resubmission", task["id"]))
            else:
                c.execute("UPDATE tasks SET expected = %s, blocked = NULL WHERE id = %s", (u.expected, task["id"]))
            c.execute("UPDATE tasks SET sequence = %s WHERE id = %s", (u.sequence, task["id"]))
        if outcome != "duplicate":
            c.execute("INSERT INTO inbox VALUES (%s,%s,%s,%s,%s,%s)",
                      (u.event_id, site["id"], u.task, u.status, outcome, why))
        new = f" to {u.expected}" if u.status == "delayed" else ""
        db.record(c, site["id"], task["source"], f"{task['title']} {u.status}{new} ({u.event_id}): {outcome}")
        return {"outcome": outcome, "message": why, "site": detail(c, site)}


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
