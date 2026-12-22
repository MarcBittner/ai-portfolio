import os
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, db, rules

app = FastAPI(title="Firm engagement board")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


class TimeEntry(BaseModel):
    staff_id: int
    hours: float = Field(gt=0, le=24)
    note: str = Field(default="", max_length=200)


def load(c, engagement_id: int | None = None) -> list[dict]:
    where = "WHERE e.id = %s" if engagement_id else ""
    rows = c.execute(
        f"""SELECT e.id, e.service, e.due, cl.name AS client, cl.contact, s.name AS owner, s.id AS owner_id,
              COALESCE((SELECT sum(t.hours * st.hourly_rate) FROM time_entries t JOIN staff st ON st.id = t.staff_id
                        WHERE t.engagement_id = e.id AND NOT t.billed), 0)::float AS unbilled,
              COALESCE((SELECT sum(hours) FROM time_entries WHERE engagement_id = e.id), 0)::float AS hours_logged
            FROM engagements e JOIN clients cl ON cl.id = e.client_id JOIN staff s ON s.id = e.owner_id
            {where} ORDER BY e.due""", (engagement_id,) if engagement_id else ()).fetchall()
    for r in rows:
        r["tasks"] = c.execute("SELECT id, title, estimate_hours::float AS estimate_hours, needs_documents, done "
                               "FROM tasks WHERE engagement_id = %s ORDER BY position", (r["id"],)).fetchall()
        r["documents"] = c.execute("SELECT id, name, requested, received FROM document_requests "
                                   "WHERE engagement_id = %s ORDER BY id", (r["id"],)).fetchall()
        missing = [d for d in r["documents"] if not d["received"]]
        r["stage"] = rules.stage(r["tasks"], missing)
        r["risk"], r["reason"] = rules.risk(r["due"], date.today(), r["tasks"], missing)
    return rows


def one(c, engagement_id: int) -> dict:
    rows = load(c, engagement_id)
    if not rows or engagement_id <= 0:
        raise HTTPException(404, "No such engagement")
    return rows[0]


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM engagements LIMIT 1")
    return {"status": "ok", "database": "postgresql"}


@app.get("/api/board")
def board() -> dict:
    with db.connect() as c:
        engagements = load(c)
        staff = c.execute(
            """SELECT s.id, s.name, s.weekly_hours,
                 COALESCE(sum(t.estimate_hours) FILTER (WHERE NOT t.done), 0)::float AS open_hours
               FROM staff s LEFT JOIN engagements e ON e.owner_id = s.id LEFT JOIN tasks t ON t.engagement_id = e.id
               GROUP BY s.id ORDER BY s.id""").fetchall()
    return {"engagements": engagements, "staff": staff,
            "totals": {"open": sum(e["stage"] != "Complete" for e in engagements),
                       "waiting": sum(e["stage"] == "Waiting on client" for e in engagements),
                       "at_risk": sum(e["risk"] != "ok" for e in engagements),
                       "unbilled": round(sum(e["unbilled"] for e in engagements), 2)}}


@app.get("/api/engagements/{engagement_id}")
def engagement(engagement_id: int) -> dict:
    with db.connect() as c:
        return one(c, engagement_id)


@app.post("/api/documents/{document_id}/received")
def received(document_id: int) -> dict:
    with db.connect() as c:
        row = c.execute("UPDATE document_requests SET received = current_date WHERE id = %s RETURNING engagement_id",
                        (document_id,)).fetchone()
        if not row:
            raise HTTPException(404, "No such document request")
        return one(c, row["engagement_id"])


@app.post("/api/tasks/{task_id}/complete")
def complete(task_id: int) -> dict:
    with db.connect() as c:
        task = c.execute("SELECT engagement_id, position, needs_documents FROM tasks WHERE id = %s FOR UPDATE",
                         (task_id,)).fetchone()
        if not task:
            raise HTTPException(404, "No such task")
        eid = task["engagement_id"]
        if c.execute("SELECT 1 FROM tasks WHERE engagement_id = %s AND position < %s AND NOT done",
                     (eid, task["position"])).fetchone():
            raise HTTPException(409, "Finish the earlier tasks first")
        if task["needs_documents"] and c.execute(
                "SELECT 1 FROM document_requests WHERE engagement_id = %s AND received IS NULL", (eid,)).fetchone():
            raise HTTPException(409, "Client documents are still missing")
        c.execute("UPDATE tasks SET done = true WHERE id = %s", (task_id,))
        return one(c, eid)


@app.post("/api/engagements/{engagement_id}/time", status_code=201)
def log_time(engagement_id: int, entry: TimeEntry) -> dict:
    with db.connect() as c:
        one(c, engagement_id)
        if not c.execute("SELECT 1 FROM staff WHERE id = %s", (entry.staff_id,)).fetchone():
            raise HTTPException(422, "No such staff member")
        c.execute("INSERT INTO time_entries (engagement_id, staff_id, hours, note) VALUES (%s,%s,%s,%s)",
                  (engagement_id, entry.staff_id, entry.hours, entry.note))
        return one(c, engagement_id)


@app.post("/api/engagements/{engagement_id}/follow-up")
def follow_up(engagement_id: int, request: Request) -> dict:
    with db.connect() as c:
        e = one(c, engagement_id)
    docs = [d["name"] for d in e["documents"] if not d["received"]]
    if not docs:
        raise HTTPException(409, "Nothing is missing for this client")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0]
    return ai.follow_up(e["contact"], e["service"], f"{e['due']:%B} {e['due'].day}", docs, e["owner"], visitor)


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
