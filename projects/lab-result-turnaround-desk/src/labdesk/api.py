import os
from datetime import UTC, date, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, db, rules

app = FastAPI(title="Lab result follow-up desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
CLINICIANS = ["Dr. Ames"]
STAFF = CLINICIANS + ["Sam (nurse)"]


class Actor(BaseModel):
    who: str


class Send(Actor):
    message: str = Field(min_length=10, max_length=1000)
    phoned: bool = False


class Match(Actor):
    patient_id: int


class Range(BaseModel):
    clinic_low: float
    clinic_high: float


def staff(who: str) -> str:
    if who not in STAFF:
        raise HTTPException(422, "Unknown staff member")
    return who


def log(c, who: str, result_id: int, action: str) -> None:
    c.execute("INSERT INTO access_log (who, result_id, action) VALUES (%s,%s,%s)", (who, result_id, action))


def load(c, result_id: int | None = None) -> list[dict]:
    ranges = {r["marker"]: r for r in c.execute("SELECT * FROM ranges")}
    where = "WHERE r.id = %s" if result_id else ""
    rows = c.execute(f"SELECT r.*, p.name AS patient FROM results r LEFT JOIN patients p ON p.id = r.patient_id {where}",
                     (result_id,) if result_id else ()).fetchall()
    now = datetime.now(UTC)
    for row in rows:
        for m in row["markers"]:
            r = ranges[m["marker"]]
            m.update(level=rules.level(m["value"], r), lab=[r["lab_low"], r["lab_high"]],
                     clinic=[r["clinic_low"], r["clinic_high"]])
        row["level"] = rules.worst([m["level"] for m in row["markers"]])
        row["status"] = rules.status(row)
        row["waited_hours"] = round(rules.hours(row["arrived_at"], row["told_at"] or now), 1)
    return rows


def one(c, result_id: int, lock: bool = False) -> dict:
    if lock:
        c.execute("SELECT 1 FROM results WHERE id = %s FOR UPDATE", (result_id,))
    rows = load(c, result_id)
    if not rows:
        raise HTTPException(404, "No such result")
    return rows[0]


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/board")
def board() -> dict:
    with db.connect() as c:
        rows = load(c)
        ranges = c.execute("SELECT * FROM ranges ORDER BY marker").fetchall()
        patients = c.execute("SELECT id, mrn, name, dob FROM patients ORDER BY mrn").fetchall()
        entries = c.execute("SELECT a.at, a.who, a.action, r.message_id FROM access_log a "
                            "JOIN results r ON r.id = a.result_id ORDER BY a.id DESC LIMIT 15").fetchall()
    open_rows = sorted((r for r in rows if r["status"] != "patient told"),
                       key=lambda r: (r["level"] != "critical", -r["waited_hours"]))
    return {"stats": rules.stats(rows, datetime.now(UTC)), "queue": open_rows, "ranges": ranges,
            "patients": patients, "log": entries, "staff": STAFF}


@app.post("/api/receive")
def receive() -> list[dict]:
    """The lab interface: resends are ignored, and a result that does not match a chart is held, never guessed."""
    out = []
    with db.connect() as c:
        patients = c.execute("SELECT * FROM patients").fetchall()
        for m in db.INBOUND:
            dob = date.fromisoformat(m["dob"])
            pid = rules.match(m["mrn"], dob, patients)
            row = c.execute(
                "INSERT INTO results (message_id, lab, panel, mrn, dob, patient_id, markers, arrived_at) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,now()) ON CONFLICT (message_id) DO NOTHING RETURNING id",
                (m["message_id"], m["lab"], m["panel"], m["mrn"], dob, pid,
                 db.markers(m["panel"], m["values"]))).fetchone()
            outcome = "duplicate, ignored" if not row else "filed to chart" if pid else "held: birth date does not match"
            out.append({"message_id": m["message_id"], "lab": m["lab"], "outcome": outcome})
    return out


@app.post("/api/results/{result_id}/open")
def open_result(result_id: int, actor: Actor) -> dict:
    who = staff(actor.who)
    with db.connect() as c:
        row = one(c, result_id)
        log(c, who, result_id, "opened")
    return row


@app.post("/api/results/{result_id}/match")
def match(result_id: int, body: Match) -> dict:
    who = staff(body.who)
    with db.connect() as c:
        row = one(c, result_id, lock=True)
        if row["status"] != "held":
            raise HTTPException(409, "This result is already on a chart")
        p = c.execute("SELECT mrn FROM patients WHERE id = %s", (body.patient_id,)).fetchone()
        if not p or p["mrn"] != row["mrn"]:
            raise HTTPException(409, "The record number on the lab report does not belong to that chart")
        c.execute("UPDATE results SET patient_id = %s WHERE id = %s", (body.patient_id, result_id))
        log(c, who, result_id, "matched by hand")
        return one(c, result_id)


@app.post("/api/results/{result_id}/sign")
def sign(result_id: int, actor: Actor) -> dict:
    who = staff(actor.who)
    if who not in CLINICIANS:
        raise HTTPException(403, "Only a clinician can sign off a result")
    with db.connect() as c:
        row = one(c, result_id, lock=True)
        if row["status"] != "needs sign-off":
            raise HTTPException(409, f"Cannot sign off: this result is {row['status']}")
        c.execute("UPDATE results SET signed_at = now(), signed_by = %s WHERE id = %s", (who, result_id))
        log(c, who, result_id, "signed off")
        return one(c, result_id)


@app.post("/api/results/{result_id}/draft")
def draft(result_id: int, actor: Actor, request: Request) -> dict:
    who = staff(actor.who)
    with db.connect() as c:
        row = one(c, result_id)
        if row["status"] != "ready to tell":
            raise HTTPException(409, "A clinician signs off before anything is written to the patient")
        log(c, who, result_id, "drafted message")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0]
    return ai.draft(row["patient"].split()[0], row["panel"], row["markers"], visitor)


@app.post("/api/results/{result_id}/send")
def send(result_id: int, body: Send) -> dict:
    who = staff(body.who)
    with db.connect() as c:
        row = one(c, result_id, lock=True)
        if row["status"] != "ready to tell":
            raise HTTPException(409, f"Cannot send: this result is {row['status']}")
        if row["level"] == "critical" and not body.phoned:
            raise HTTPException(409, "A critical value needs a phone call first. Tick the box once you have called.")
        c.execute("UPDATE results SET told_at = now(), told_by = %s, message = %s WHERE id = %s",
                  (who, body.message, result_id))
        log(c, who, result_id, "told patient" + (" after phoning" if body.phoned else ""))
        return one(c, result_id)


@app.put("/api/ranges/{marker}")
def set_range(marker: str, body: Range) -> dict:
    if body.clinic_low >= body.clinic_high:
        raise HTTPException(422, "Low must be below high")
    with db.connect() as c:
        row = c.execute("UPDATE ranges SET clinic_low = %s, clinic_high = %s WHERE marker = %s RETURNING *",
                        (body.clinic_low, body.clinic_high, marker)).fetchone()
    if not row:
        raise HTTPException(404, "No such marker")
    return row


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
