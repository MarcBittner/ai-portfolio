import threading
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, rules

write_lock = threading.Lock()


@asynccontextmanager
async def lifespan(_app):
    with db.connect() as conn:
        db.reset(conn)
    yield


app = FastAPI(title="Yard pre-marshal desk", lifespan=lifespan)


class Skip(BaseModel):
    reason: Literal["Reefer is plugged in", "No crane free tonight", "Trucker called, will be late",
                    "Yard record is wrong"]


class Feed(BaseModel):
    rows: str = Field(min_length=1, max_length=2000)


def state(conn):
    yard, due = db.yard_and_due(conn)
    loaded, _ = db.yard_and_due(conn, loaded=True)
    truckers = {a["no"]: a["trucker"] for a in conn.execute("SELECT no, trucker FROM appointments")}
    decisions = conn.execute("SELECT container_no, pickup_at, action, reason, moves FROM decisions ORDER BY id").fetchall()
    skipped = {d["container_no"] for d in decisions if d["action"] == "skip"}
    jobs = []
    for number in sorted(due, key=lambda n: (due[n], n)):
        job = None if number in skipped else rules.plan_job(yard, due, number)
        if job:
            key, depth = rules.find(yard, number)
            jobs.append({"container": number, "pickup": due[number].strftime("%H:%M"), "trucker": truckers[number],
                         "slot": rules.slot(key, depth + 1), "on_top": len(yard[key]) - depth - 1,
                         "stack": key, "moves": job["moves"]})
    accepted = [d for d in decisions if d["action"] == "accept"]
    return {
        "shift": "Night of Mon 21 Dec, gate opens Tue 06:00",
        "jobs": jobs,
        "yard": [{"bay": k[0], "row": k[1], "boxes": [
            {"no": n, "due": due[n].strftime("%H:%M") if n in due else None} for n in s]} for k, s in yard.items()],
        "outlook": {"appointments": len(due), "no_action": rules.morning_rehandles(loaded, due),
                    "with_plan": rules.morning_rehandles(yard, due), "night_moves": sum(d["moves"] for d in accepted)},
        "decisions": [{**d, "pickup_at": d["pickup_at"].strftime("%H:%M")} for d in decisions],
        "quarantine": conn.execute("SELECT source, line, raw, reason FROM quarantine ORDER BY source, line").fetchall(),
        "rows": {t: conn.execute(f"SELECT count(*) AS n FROM {t}").fetchone()["n"]
                 for t in ("raw_yard", "containers", "raw_appointments", "appointments")},
    }


def pending_job(conn, number):
    yard, due = db.yard_and_due(conn)
    decided = conn.execute("SELECT 1 FROM decisions WHERE container_no = %s AND action = 'skip'", (number,)).fetchone()
    job = rules.plan_job(yard, due, number) if number in due and not decided else None
    if not job:
        raise HTTPException(409, "That job is no longer open. The list has been refreshed.")
    return job, due[number]


@app.get("/health")
def health():
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/state")
def get_state():
    with db.connect() as conn:
        return state(conn)


@app.get("/api/sql")
def get_sql():
    return {"yard": db.sql("load_yard.sql"), "appointments": db.sql("load_appointments.sql")}


@app.post("/api/jobs/{number}/accept")
def accept(number: str):
    with write_lock, db.connect() as conn:
        job, pickup = pending_job(conn, number)
        if job["moves"] is None:
            raise HTTPException(409, "No safe slot for the boxes on top. Skip it or free a stack first.")
        db.save_moves(conn, job["moves"])
        conn.execute("INSERT INTO decisions (container_no, pickup_at, action, moves) VALUES (%s, %s, 'accept', %s)",
                     (number, pickup, len(job["moves"])))
        return state(conn)


@app.post("/api/jobs/{number}/skip")
def skip(number: str, body: Skip):
    with write_lock, db.connect() as conn:
        _, pickup = pending_job(conn, number)
        conn.execute("INSERT INTO decisions (container_no, pickup_at, action, reason, moves) "
                     "VALUES (%s, %s, 'skip', %s, 0)", (number, pickup, body.reason))
        return state(conn)


@app.post("/api/feed")
def feed(body: Feed):
    lines = [line.split(",") for line in body.rows.replace("\x00", "").splitlines() if line.strip()]
    if len(lines) > 20 or any(len(parts) != 3 for parts in lines):
        raise HTTPException(422, "Up to 20 rows, each: container, pickup time, trucker")
    with write_lock, db.connect() as conn:
        if conn.execute("SELECT count(*) AS n FROM raw_appointments").fetchone()["n"] + len(lines) > 200:
            raise HTTPException(409, "The demo extract is full. Press Reset shift.")
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO raw_appointments (container_no, pickup_time, trucker) VALUES (%s, %s, %s)",
                            [[p.strip()[:60] for p in parts] for parts in lines])
        db.load_appointments(conn)
        return state(conn)


@app.post("/api/reset")
def reset():
    with write_lock, db.connect() as conn:
        db.reset(conn)
        return state(conn)


app.mount("/", StaticFiles(directory=db.HERE / "static", html=True))
